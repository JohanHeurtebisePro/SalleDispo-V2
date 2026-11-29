"""Cree un compte super-admin. Le mot de passe est saisi masque, jamais en argument."""
import getpass
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import database as db  # noqa: E402


def main() -> int:
    db.init_db()
    supers = [u["username"] for u in db.get_all_users()
              if u["role"] == "admin" and u["site_id"] is None and u["actif"]]
    if supers and "--forcer" not in sys.argv:
        print("Super-admin deja present : " + ", ".join(supers) + ". Rien a faire.")
        return 0
    username = input("Identifiant du super-admin [admin] : ").strip().lower() or "admin"
    if not re.fullmatch(r"[a-z0-9._\-]+", username):
        print("Identifiant invalide : minuscules, chiffres, points, tirets, underscores.")
        return 1
    if db.get_user(username):
        print("Cet identifiant existe deja.")
        return 1
    nom = input("Nom complet [Administrateur] : ").strip() or "Administrateur"
    while True:
        mdp = getpass.getpass("Mot de passe (12 caracteres minimum, saisie masquee) : ")
        if len(mdp) < 12:
            print("Trop court.")
        elif mdp != getpass.getpass("Confirmation : "):
            print("Les deux saisies different.")
        else:
            break
    if not db.create_user(username, mdp, nom, role="admin"):
        print("Echec de la creation.")
        return 1
    print(f"Super-admin '{username}' cree.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
