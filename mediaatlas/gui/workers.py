from PySide6.QtCore import QObject, Signal, Slot
from mediaatlas.api.igdb_client import IGDBClient
from mediaatlas.domain.enums import GameSort

class GameLoadWorker(QObject):

    result_ready = Signal(object)
    finished = Signal()
    error = Signal(str)

    def __init__(self, client: IGDBClient, query: str | None = None, 
                 sort_mode: GameSort = GameSort.TOP_RATED, page: int = 1, 
                 page_size: int = 20, min_critic_rating: float | None = None, 
                 min_critic_reviews: int | None = None, platform_id: int | None = None
                 , release_year: int | None = None):
        super().__init__()
        self.query = query
        self.client = client
        self.sort_mode = sort_mode
        self.page = page
        self.page_size = page_size
        self.min_critic_rating = min_critic_rating
        self.min_critic_reviews = min_critic_reviews
        self.platform_id = platform_id
        self.release_year = release_year
    @Slot()
    def run(self):
        try:
            if self.query is None:
                games = self.client.discover_games(page = self.page, page_size = self.page_size, sort_mode=self.sort_mode, 
                                                   min_critic_rating=self.min_critic_rating, min_critic_reviews=self.min_critic_reviews, 
                                                   platform_id=self.platform_id, release_year=self.release_year
                                                   )
                                                   

            else:
                games = self.client.search_games(self.query, self.page, self.page_size, min_critic_rating=self.min_critic_rating, 
                                                 min_critic_reviews=self.min_critic_reviews, platform_id=self.platform_id, release_year=self.release_year
                                                 )

            self.result_ready.emit(games)
        except Exception as exc:
            self.error.emit(str(exc))
        finally:
            self.finished.emit()



# Mevcut importlarını ve GameLoadWorker sınıfını KORU.

class GameDetailWorker(QObject):

    result_ready = Signal(object)
    error = Signal(str)
    finished = Signal()

    def __init__(
        self,
        client: IGDBClient,
        external_id: str
    ):
        super().__init__()


        self.client = client
        self.external_id = external_id


    @Slot()
    def run(self):

        try:
            game = self.client.get_game_by_id(self.external_id)
            self.result_ready.emit(game)
        except Exception as exc:
            self.error.emit(str(exc))

        finally:
            self.finished.emit()

