import requests 
import random
import truststore
truststore.inject_into_ssl()

def get_random_hindi_movies()
    TMDB_API_KEY = '28f236493b359c3115502d8fab147b79'

    BASE_URL = "https://api.themoviedb.org/3/discover/movie"

    random_page = random.randint(1, 10)

    headers = {
        "accept": "application/json"
    }

    params = {
            "api_key": TMDB_API_KEY,
            "with_original_language": "hi",
            "sort_by": "popularity.desc",
            "vote_count.gte": 50,
            "page": random_page,
        }

    res = requests.get(url=BASE_URL, params= params, headers= headers)
    res.raise_for_status()