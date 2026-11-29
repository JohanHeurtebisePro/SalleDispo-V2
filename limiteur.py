"""
limiteur.py — Limitation des tentatives de connexion, en mémoire.

Deux compteurs d'échecs sur une fenêtre glissante :
  - par IP     : 5 échecs, tous comptes confondus ;
  - par compte : 15 échecs, toutes IP confondues.
Une connexion réussie n'efface que les échecs de ce compte depuis cette IP : se
connecter à son propre compte ne permet donc plus de continuer à en attaquer un autre.
Suppose un seul processus (waitress) ; l'état est perdu au redémarrage.
"""
import threading
import time


class Limiteur:
    def __init__(self, max_ip=5, max_compte=15, fenetre=300, blocage=300,
                 blocage_max=3600, horloge=time.monotonic):
        self.max_ip = max_ip
        self.max_compte = max_compte
        self.fenetre = fenetre
        self.blocage = blocage
        self.blocage_max = blocage_max
        self._horloge = horloge
        self._verrou = threading.Lock()
        self.reinitialiser()

    def reinitialiser(self):
        self._echecs = {}    # (ip, compte) -> [instants]
        self._blocages = {}  # ("ip", ip) ou ("compte", compte) -> (fin, niveau)

    @staticmethod
    def _cles(ip, compte):
        return ("ip", ip), ("compte", compte)

    def _purger(self, t):
        for cle, instants in list(self._echecs.items()):
            recents = [x for x in instants if x > t - self.fenetre]
            if recents:
                self._echecs[cle] = recents
            else:
                del self._echecs[cle]
        for cle, (fin, _) in list(self._blocages.items()):
            if t > fin + self.blocage_max:   # le niveau retombe après une heure calme
                del self._blocages[cle]

    def attente(self, ip, compte) -> int:
        """Secondes à attendre avant une nouvelle tentative (0 si autorisée)."""
        with self._verrou:
            t = self._horloge()
            restant = max(self._blocages.get(c, (0, 0))[0] - t for c in self._cles(ip, compte))
            return max(0, int(restant + 0.999))

    def echec(self, ip, compte) -> tuple[int, int]:
        """Enregistre un échec. Retourne (secondes de blocage, tentatives restantes pour l'IP)."""
        with self._verrou:
            t = self._horloge()
            self._purger(t)
            self._echecs.setdefault((ip, compte), []).append(t)
            total_ip = sum(len(v) for (i, _), v in self._echecs.items() if i == ip)
            total_compte = sum(len(v) for (_, c), v in self._echecs.items() if c == compte)
            duree = 0
            for cle, total, maxi, indice in (
                (("ip", ip), total_ip, self.max_ip, 0),
                (("compte", compte), total_compte, self.max_compte, 1),
            ):
                if total >= maxi:
                    niveau = self._blocages.get(cle, (0, 0))[1]
                    secondes = min(self.blocage * 2 ** niveau, self.blocage_max)
                    self._blocages[cle] = (t + secondes, min(niveau + 1, 10))
                    for k in [k for k in self._echecs if k[indice] == cle[1]]:
                        del self._echecs[k]
                    duree = max(duree, secondes)
            return duree, max(0, self.max_ip - total_ip)

    def succes(self, ip, compte):
        with self._verrou:
            self._echecs.pop((ip, compte), None)
