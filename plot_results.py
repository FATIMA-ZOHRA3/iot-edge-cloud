"""Crée les graphiques des résultats agrégés."""
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
from pathlib import Path


ROOT = Path(__file__).resolve().parent
INPUT_PATH = ROOT / "docs" / "resultats_charge.csv"
REQUIRED_COLUMNS = {
    "nb_capteurs",
    "flux",
    "messages_moy",
    "octets_moy",
    "latence_moy_ms",
    "latence_ecart_type_ms",
}


def charger_resultats() -> pd.DataFrame:
    """Charge et vérifie le tableau produit par l'agrégateur."""
    resultats = pd.read_csv(INPUT_PATH)
    manquantes = REQUIRED_COLUMNS - set(resultats.columns)
    if manquantes:
        raise ValueError(
            "Le CSV doit d'abord être produit par aggregate_results.py; "
            f"colonnes manquantes : {', '.join(sorted(manquantes))}"
        )
    return resultats.sort_values(["nb_capteurs", "flux"])


def graphique_latence(resultats: pd.DataFrame) -> None:
    """Trace les latences Cloud et Edge avec leurs écarts-types."""
    figure, axe = plt.subplots(figsize=(9, 6))
    for flux in ("cloud", "edge"):
        donnees = resultats[resultats["flux"] == flux].copy()
        donnees = donnees[donnees["latence_moy_ms"] > 0]
        if donnees.empty:
            continue
        moyennes = donnees["latence_moy_ms"].astype(float).tolist()
        ecarts = donnees["latence_ecart_type_ms"].fillna(0).astype(float).tolist()
        erreurs_basses = [
            min(ecart, moyenne * 0.99)
            for moyenne, ecart in zip(moyennes, ecarts)
        ]
        axe.errorbar(
            donnees["nb_capteurs"],
            moyennes,
            yerr=[erreurs_basses, ecarts],
            marker="o",
            capsize=4,
            label=flux.capitalize(),
        )
    axe.set_yscale("log")
    axe.set_title("Latence moyenne selon le nombre de capteurs")
    axe.set_xlabel("Nombre de capteurs")
    axe.set_ylabel("Latence moyenne (ms)")
    axe.legend(title="Flux")
    axe.grid(True, which="both", linestyle="--", alpha=0.4)
    figure.tight_layout()
    figure.savefig(ROOT / "docs" / "latence_moyenne.png", dpi=150)
    plt.close(figure)


def graphique_repartition(
    resultats: pd.DataFrame,
    champ: str,
    titre: str,
    axe_y: str,
    nom_fichier: str,
) -> None:
    """Trace les valeurs moyennes par flux et nombre de capteurs."""
    tableau = resultats.pivot(
        index="nb_capteurs",
        columns="flux",
        values=champ,
    ).sort_index()
    axe = tableau.plot(kind="bar", figsize=(10, 6))
    axe.set_title(titre)
    axe.set_xlabel("Nombre de capteurs")
    axe.set_ylabel(axe_y)
    axe.legend(title="Flux")
    axe.grid(axis="y", linestyle="--", alpha=0.4)
    axe.figure.tight_layout()
    axe.figure.savefig(ROOT / "docs" / nom_fichier, dpi=150)
    plt.close(axe.figure)


def main() -> None:
    resultats = charger_resultats()
    graphique_latence(resultats)
    graphique_repartition(
        resultats,
        "messages_moy",
        "Nombre moyen de messages par flux",
        "Nombre de messages",
        "messages_par_flux.png",
    )
    graphique_repartition(
        resultats,
        "octets_moy",
        "Volume moyen de données par flux",
        "Octets",
        "octets_par_flux.png",
    )
    print("Graphiques créés dans docs/.")


if __name__ == "__main__":
    main()
