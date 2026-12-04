"""Agrège les CSV produits par les essais automatisés."""
import csv
import statistics
from collections import defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parent
INPUT_PATTERN = "bench_*capteurs_essai*.csv"
OUTPUT_PATH = ROOT / "docs" / "resultats_charge.csv"
OUTPUT_FIELDS = [
    "nb_capteurs",
    "flux",
    "messages_moy",
    "messages_ecart_type",
    "octets_moy",
    "octets_ecart_type",
    "latence_moy_ms",
    "latence_ecart_type_ms",
    "nb_essais",
]


def ecart_type(values: list[float]) -> float:
    """Retourne l'écart-type d'échantillon, ou zéro pour un seul essai."""
    return statistics.stdev(values) if len(values) > 1 else 0.0


def lire_essais() -> dict:
    """Lit les résultats par nombre de capteurs, flux et numéro d'essai."""
    fichiers = sorted((ROOT / "results").glob(INPUT_PATTERN))
    if not fichiers:
        raise SystemExit(f"Aucun fichier correspondant à results/{INPUT_PATTERN}")

    groupes = defaultdict(lambda: {
        "messages": [],
        "octets": [],
        "latences": [],
        "essais": set(),
    })
    for chemin in fichiers:
        with chemin.open(newline="", encoding="utf-8-sig") as fichier:
            lecteur = csv.DictReader(fichier)
            champs = set(lecteur.fieldnames or [])
            requis = {"nb_capteurs", "essai", "flux", "messages", "octets",
                      "latence_moyenne_ms"}
            manquants = requis - champs
            if manquants:
                raise ValueError(
                    f"{chemin.name} ne contient pas les colonnes : "
                    f"{', '.join(sorted(manquants))}"
                )

            for ligne in lecteur:
                cle = (int(ligne["nb_capteurs"]), ligne["flux"])
                groupe = groupes[cle]
                groupe["messages"].append(float(ligne["messages"]))
                groupe["octets"].append(float(ligne["octets"]))
                if ligne["latence_moyenne_ms"].strip():
                    groupe["latences"].append(float(ligne["latence_moyenne_ms"]))
                groupe["essais"].add(int(ligne["essai"]))
    return groupes


def calculer_lignes(groupes: dict) -> list[dict]:
    """Calcule les moyennes, écarts-types et nombres d'essais."""
    lignes = []
    for (nb_capteurs, flux), valeurs in sorted(groupes.items()):
        latences = valeurs["latences"]
        lignes.append({
            "nb_capteurs": nb_capteurs,
            "flux": flux,
            "messages_moy": f"{statistics.mean(valeurs['messages']):.2f}",
            "messages_ecart_type": f"{ecart_type(valeurs['messages']):.2f}",
            "octets_moy": f"{statistics.mean(valeurs['octets']):.2f}",
            "octets_ecart_type": f"{ecart_type(valeurs['octets']):.2f}",
            "latence_moy_ms": f"{statistics.mean(latences):.2f}" if latences else "",
            "latence_ecart_type_ms": f"{ecart_type(latences):.2f}" if latences else "",
            "nb_essais": len(valeurs["essais"]),
        })
    return lignes


def ecrire_csv(lignes: list[dict]) -> None:
    """Écrit le tableau agrégé en UTF-8 sans BOM."""
    with OUTPUT_PATH.open("w", newline="", encoding="utf-8") as fichier:
        ecrivain = csv.DictWriter(fichier, fieldnames=OUTPUT_FIELDS)
        ecrivain.writeheader()
        ecrivain.writerows(lignes)


def afficher_markdown(lignes: list[dict]) -> None:
    """Affiche le tableau agrégé au format Markdown."""
    print("| " + " | ".join(OUTPUT_FIELDS) + " |")
    print("| " + " | ".join("---" for _ in OUTPUT_FIELDS) + " |")
    for ligne in lignes:
        print("| " + " | ".join(str(ligne[champ]) for champ in OUTPUT_FIELDS) + " |")


def main() -> None:
    lignes = calculer_lignes(lire_essais())
    ecrire_csv(lignes)
    print(f"Résultats agrégés écrits dans {OUTPUT_PATH.relative_to(ROOT)}")
    afficher_markdown(lignes)


if __name__ == "__main__":
    main()
