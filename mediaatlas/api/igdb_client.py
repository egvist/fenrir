import math

import httpx
import time

from mediaatlas.api.igdb_mapper import map_igdb_game
from mediaatlas.domain.models import MediaItem
from mediaatlas.domain.enums import GameSort, MediaType
from mediaatlas.api.date_filters import year_to_unix_range

class IGDBClient:
    AUTH_BASE_URL = "https://id.twitch.tv"
    API_BASE_URL = "https://api.igdb.com/v4"

    SORT_OPTIONS = {
        GameSort.TOP_RATED: "aggregated_rating desc",
        GameSort.NEWEST: "first_release_date desc",
        GameSort.OLDEST: "first_release_date asc",
        GameSort.NAME_ASC: "name asc",
        GameSort.NAME_DESC: "name desc"
    }


    def __init__(self, client_id: str, client_secret: str):
        if not client_id or not client_secret:
            raise ValueError("Missing Twitch credentials")

        self.client_id = client_id
        self.client_secret = client_secret

        # Cache
        self._access_token: str | None = None
        self._token_expires_at: float = 0.0

    def _get_access_token(self) -> str:
        if (self._access_token is not None and time.monotonic() < self._token_expires_at):
            return self._access_token
        payload = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "grant_type": "client_credentials"
        }
        
        with httpx.Client(
            base_url=self.AUTH_BASE_URL,
            timeout=10.0
        ) as client:
            response = client.post(
                "/oauth2/token",
                data=payload
            )

            response.raise_for_status()
            auth_data = response.json()
            self._access_token = auth_data["access_token"]
            expires_in = auth_data["expires_in"]
            self._token_expires_at = (time.monotonic() + max(0, expires_in - 60))

        return auth_data["access_token"]

    def search_games(self, title:str, page: int = 1, page_size: int = 5,
                    min_critic_rating: float | None = None, min_critic_reviews: int | None = None, 
                    platform_id: int | None = None, release_year: int | None = None) -> list[MediaItem]:
        if not title.strip():
            raise ValueError("Search title cannot be empty")

        if type(page) is not int or page < 1:
            raise ValueError("Page must be a positive number")

        if type(page_size) is not int or (page_size > 50 or page_size < 1):
            raise ValueError("Page size must be between 1-50")

        if platform_id is not None:
            if type(platform_id) is not int or platform_id <= 0:
                raise ValueError("Platform ID must be a positive integer")

        if min_critic_rating is not None:
            if type(min_critic_rating) not in (int, float):
                raise ValueError("Minimum critic rating must be numeric")

            if not math.isfinite(min_critic_rating):
                raise ValueError("Minimum critic rating must be finite")

            if not 0 <= min_critic_rating <= 100:
                raise ValueError("Minimum critic rating must be between 0 and 100")

        if min_critic_reviews is not None:
            if type(min_critic_reviews) is not int or min_critic_reviews < 0:
                raise ValueError(
                    "Minimum critic reviews must be a non-negative integer"
                )

        # Pagination
        offset = (page-1) * page_size

        safe_title = title.replace("\\", "\\\\").replace('"', '\\"')

        conditions = []
        
        if min_critic_rating is not None:
            conditions.append(f"aggregated_rating >= {min_critic_rating}")
        if min_critic_reviews is not None:
            conditions.append(f"aggregated_rating_count >= {min_critic_reviews}")

        if platform_id is not None:
            conditions.append(f"platforms = ({platform_id})")

        if release_year is not None:

            start_unix, end_unix = year_to_unix_range(release_year)

            conditions.append(f"first_release_date >= {start_unix}")

            conditions.append(f"first_release_date < {end_unix}")

        where_clause = "where " + " & ".join(conditions) + ";" if conditions else ""

        query = f"""
        fields id, name, summary, cover.image_id, first_release_date, genres.name,
            aggregated_rating, aggregated_rating_count;
        {where_clause}
        search "{safe_title}";
        limit {page_size};
        offset {offset};
        """

        games = self._request_games(query)

        # return list of MediaItem object
        return [map_igdb_game(game) for game in games]

    # return games response as json
    def _request_games(self, query: str) -> list[dict]:
        for attempt in range(2):
            access_token = self._get_access_token()
            headers = {
                "Client-ID": self.client_id,
                "Authorization": f"Bearer {access_token}",
                "Accept": "application/json"
                }
            with httpx.Client(
                base_url=self.API_BASE_URL,
                headers=headers,
                timeout=10.0
            ) as client:
                response = client.post("/games", content=query)
                if response.status_code == 401 and attempt == 0:
                    self._invalidate_access_token()
                    continue
                response.raise_for_status()
                games = response.json()
            return games


    def _invalidate_access_token(self) -> None:
        self._access_token = None
        self._token_expires_at = 0.0



    def discover_games(self, page: int = 1, page_size: int = 20, sort_mode: GameSort = GameSort.TOP_RATED, 
                       min_critic_rating: float | None = None, min_critic_reviews: int | None = None, 
                       platform_id: int | None = None, release_year: int | None = None) -> list[MediaItem]:

        if type(page) is not int or page < 1:
            raise ValueError("Page must be a positive integer")

        if type(page_size) is not int or not 1 <= page_size <= 50:
            raise ValueError("Page size must be between 1 and 50")

        if type(sort_mode) is not GameSort:
            raise ValueError("Sorting mode should be selected given modes")

        if platform_id is not None:
            if type(platform_id) is not int or platform_id <= 0:
                raise ValueError("Platform ID must be a positive integer")



        if min_critic_rating is not None:
            if type(min_critic_rating) not in (int, float):
                raise ValueError("Minimum critic rating must be numeric")

            if not math.isfinite(min_critic_rating):
                raise ValueError("Minimum critic rating must be finite")

            if not 0 <= min_critic_rating <= 100:
                raise ValueError("Minimum critic rating must be between 0 and 100")

        if min_critic_reviews is not None:
            if type(min_critic_reviews) is not int or min_critic_reviews < 0:
                raise ValueError(
                    "Minimum critic reviews must be a non-negative integer"
                )
            
        conditions = []

        if sort_mode == GameSort.TOP_RATED:
            conditions.append("aggregated_rating != null")

            if min_critic_reviews is None:
                conditions.append("aggregated_rating_count >= 3")

        if min_critic_rating is not None:
            conditions.append(f"aggregated_rating >= {min_critic_rating}")
        if min_critic_reviews is not None:
            conditions.append(f"aggregated_rating_count >= {min_critic_reviews}")

        if platform_id is not None:
            conditions.append(f"platforms = ({platform_id})")

        if release_year is not None:

            start_unix, end_unix = year_to_unix_range(release_year)

            conditions.append(f"first_release_date >= {start_unix}")

            conditions.append(f"first_release_date < {end_unix}")

        sort_query_add = self.SORT_OPTIONS[sort_mode]
        offset = (page-1) * page_size

    

        where_clause = (
            "where " + " & ".join(conditions) + ";"
            if conditions
            else ""
        )

        query = f"""
            fields id, name, summary, cover.image_id,
                first_release_date, genres.name,
                aggregated_rating, aggregated_rating_count;

            {where_clause}

            sort {sort_query_add};
            limit {page_size};
            offset {offset};
        """

        games = self._request_games(query)

        return [map_igdb_game(game) for game in games]

    def get_game_by_id(self, external_id: str) -> MediaItem | None:

        if (
            not isinstance(external_id, str)
            or not external_id.isascii()
            or not external_id.isdecimal()
            or int(external_id) <= 0
        ):
            raise ValueError("Invalid game ID")


        query = f"""
            fields
                id,
                name,
                summary,
                cover.image_id,
                genres.name,
                first_release_date,
                aggregated_rating,
                aggregated_rating_count;
            where id = {external_id};
            limit 1;
        """

        games = self._request_games(query)

        if not games:
            return None

        raw_game = games[0]

        game = map_igdb_game(raw_game)

        return game

        
