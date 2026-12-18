"""Types de base partagés. Aucun champ ne permet de stocker une identité."""

from __future__ import annotations

from dataclasses import dataclass

BBox = tuple[float, float, float, float]


@dataclass(frozen=True)
class Track:
    """Piste de personne : identifiant temporaire (EF3), sans lien avec une identité."""

    track_id: int
    bbox: BBox
    conf: float = 1.0

    @property
    def foot(self) -> tuple[float, float]:
        """Point au sol (bas-milieu de la boîte), utilisé pour zones et lignes."""
        x1, _, x2, y2 = self.bbox
        return ((x1 + x2) / 2.0, y2)
