"""
LocationQuery — construye la query de búsqueda y la URL de Google Maps
a partir de una palabra clave y una ubicación desglosada.

Ejemplo:
    query = LocationQuery(keyword="restaurantes", city="Guadalajara", state="Jalisco")
    query.as_url()
    # https://www.google.com/maps/search/restaurantes+Guadalajara+Jalisco+M%C3%A9xico
"""

from dataclasses import dataclass
from urllib.parse import quote_plus


@dataclass
class LocationQuery:
    keyword: str          # término de búsqueda: "restaurantes", "dentistas"
    country: str = ""     # país:     "México"
    state: str = ""       # estado:   "Jalisco"
    city: str = ""        # ciudad:   "Guadalajara"
    neighborhood: str = ""# colonia:  "Chapultepec"

    def as_search_string(self) -> str:
        """
        Arma la query concatenando de más específico a más general.
        Partes vacías se omiten.
        """
        parts = [self.keyword] + [
            p.strip()
            for p in [self.neighborhood, self.city, self.state, self.country]
            if p.strip()
        ]
        return " ".join(parts)

    def as_url(self) -> str:
        return f"https://www.google.com/maps/search/{quote_plus(self.as_search_string())}"

    def as_dict(self) -> dict:
        """Serialización para guardar en search_params JSONB del job."""
        return {
            "keyword": self.keyword,
            "country": self.country,
            "state": self.state,
            "city": self.city,
            "neighborhood": self.neighborhood,
        }
