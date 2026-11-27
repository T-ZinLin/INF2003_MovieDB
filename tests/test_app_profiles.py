"""Focused profile tests with BSON fixtures; no live writes or database access."""

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
import unittest
from unittest.mock import patch

from bson import Decimal128, Int64
from pymongo.errors import ExecutionTimeout, InvalidName, InvalidURI, OperationFailure, ServerSelectionTimeoutError

from app import create_app
from app.db import DatabaseConfigurationError
from app.presentation import utc_date
from app.catalogue import eligible_mongo


def movie_fixture():
    return {
        "_id": Int64(27205), "title": "Inception", "original_title": "Inception",
        "release_date": datetime(2010, 7, 15), "runtime": 148,
        "overview": "A story about dreams.", "tagline": "Your mind is the scene of the crime.",
        "status": "Released", "original_language": "en", "schema_version": 1,
        "ratings": {"vote_average": Decimal128("8.364"), "vote_count": 34495},
        "popularity": Decimal128("0.1928571428571428"),
        "financials": {"budget": Int64(160000000), "revenue": Int64(825532764)},
        "genres": [{"genre_id": 1, "name": "Action"}],
        "production_companies": [{"company_id": 97322, "name": "Legendary Pictures"}],
        "production_countries": [{"country_id": 238, "name": "United States of America"}],
        "spoken_languages": [{"language_id": 40, "name": "English"}],
        "imdb_id": "tt1375666", "keywords": {"source_text": "dream, shared dream, rescue"},
        "source": {"genres_raw": " Action ", "production_companies_raw": "Legendary Pictures",
                   "production_countries_raw": "United States of America", "spoken_languages_raw": "English",
                   "company_parse": {"status": "SAFE", "reason": "normal_comma_space_list", "source_row": Int64(1)}},
    }


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app({"TESTING": True})
        self.client = self.app.test_client()
        self.db_patch = patch("app.profiles.get_mongodb")
        self.database = self.db_patch.start()
        self.addCleanup(self.db_patch.stop)
        self.find_one = self.database.return_value.movies.find_one
        self.movie = movie_fixture()
        self.find_one.return_value = self.movie
        self.sql_patch = patch("app.db.mysql.connector.connect")
        self.sql = self.sql_patch.start()
        self.addCleanup(self.sql_patch.stop)

    def tearDown(self):
        self.sql.assert_not_called()
        # Profile operations are restricted to the single-document read method.
        self.assertTrue(all(call[0] == 'movies.find_one' for call in self.database.return_value.mock_calls))

    def test_complete_profile_and_int64_lookup(self):
        response = self.client.get("/movies/27205")
        self.assertEqual(response.status_code, 200)
        self.find_one.assert_called_once_with({"_id": Int64(27205), **eligible_mongo()}, max_time_ms=2000)
        self.assertIs(type(self.find_one.call_args.args[0]["_id"]), Int64)
        for text in ("Inception", "2010-07-15", "15 Jul 2010", "148 min", "Released", "Original language",
                     "English (en)",
                     "en", "English", "A story about dreams.", "Your mind is the scene of the crime.",
                     "8.364", "34,495", "0.1928571428571428", "160,000,000", "825,532,764",
                     "Action", "Legendary Pictures", "United States of America", "tt1375666",
                     "SAFE", "normal_comma_space_list", "Original logical source row"):
            self.assertIn(text.encode(), response.data)
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertIn(b'<dt>Runtime</dt>', response.data)
        self.assertNotIn(b'Runtime (minutes)', response.data)

    def test_search_link_handoff_and_back_navigation(self):
        class Links(HTMLParser):
            def __init__(self): super().__init__(); self.links=[]
            def handle_starttag(self, tag, attrs):
                if tag == 'a': self.links.append(dict(attrs).get('href', ''))
        from decimal import Decimal
        row = {"movie_id": 27205, "title": "Inception", "release_date": None,
               "vote_average": Decimal("8.364"), "vote_count": 34495}
        with patch("app.routes.search_movies", return_value=[row]):
            result = self.client.get('/movies', query_string={"q": "Ince%_\\"})
        links=Links(); links.feed(result.get_data(as_text=True))
        detail=next(url for url in links.links if url.startswith('/movies/27205?'))
        response=self.client.get(detail)
        self.assertEqual(response.status_code, 200)
        links=Links(); links.feed(response.get_data(as_text=True))
        back=next(url for url in links.links if url.startswith('/movies?q='))
        from urllib.parse import parse_qs, urlsplit
        self.assertEqual(parse_qs(urlsplit(back).query)["q"], ["Ince%_\\"])
        self.find_one.assert_called_once()

    def test_invalid_ids_never_connect(self):
        for identity in ('abc', '0', '-1', '+1', '01', '1.5', '1e3', '１２', ' 1',
                         str(2**63), '9' * 100):
            with self.subTest(identity=identity):
                response=self.client.get('/movies/' + identity)
                self.assertEqual(response.status_code, 400)
                self.assertIn(b'Invalid movie ID', response.data)
        self.database.assert_not_called()

    def test_maximum_signed_id_remains_exact(self):
        self.movie['_id']=Int64(2**63-1)
        response=self.client.get('/movies/9223372036854775807')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'TMDB 9223372036854775807', response.data)
        identity=self.find_one.call_args.args[0]['_id']
        self.assertIs(type(identity), Int64)
        self.assertEqual(identity, 2**63-1)

    def test_nonexistent_movie_returns_404(self):
        self.find_one.return_value=None
        response=self.client.get('/movies/9223372036854775807?q=Star')
        self.assertEqual(response.status_code, 404)
        self.assertIn(b'Movie profile not found', response.data)
        self.assertIn(b'/movies?q=Star', response.data)

    def test_missing_optional_fields_render(self):
        self.find_one.return_value={"_id": Int64(1), "title": "Minimal movie"}
        response=self.client.get('/movies/1')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Not provided', response.data)
        self.assertIn(b'profile-label-empty">No genre recorded</li>', response.data)

    def test_null_absent_and_zero_are_distinct(self):
        self.movie['financials']={"budget": None, "revenue": Int64(0)}
        self.movie['ratings']={"vote_average": Decimal128('0.000'), "vote_count": 0}
        del self.movie['keywords']
        response=self.client.get('/movies/27205')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'<dd>Not available</dd>', response.data)
        self.assertIn(b'<dd>0</dd>', response.data)
        # Rating shows 1 decimal place; the exact stored 0.000 stays in the tooltip.
        self.assertIn(b'title="0.000">0.0</span>', response.data)
        self.assertIn(b'class="profile-text source-text">Not provided</p>', response.data)
        self.movie['keywords']=None
        response=self.client.get('/movies/27205')
        self.assertIn(b'class="profile-text source-text">Not available</p>', response.data)

    def test_exact_large_finances_and_decimal_precision(self):
        self.movie['financials']={"budget": Int64(9007199254740993), "revenue": Int64(9223372036854775807)}
        self.movie['popularity']=Decimal128('12345678901234567.12345678901234567')
        response=self.client.get('/movies/27205')
        for text in (b'9,007,199,254,740,993', b'9,223,372,036,854,775,807', b'12345678901234567.12345678901234567'):
            self.assertIn(text, response.data)
        self.assertIn(b'USD', response.data)
        self.assertIn(b'US$9,007,199,254,740,993', response.data)

    def test_poster_backdrop_and_offline_fallbacks(self):
        self.movie.update(poster_path='/oYuLEt3zVCKq57qu2F8dT7NIa6f.jpg', backdrop_path='/8ZTVqvKDQ8emSGUEMjsS4yHAwrp.jpg')
        html = self.client.get('/movies/27205').get_data(as_text=True)
        self.assertIn('src="https://image.tmdb.org/t/p/w342/oYuLEt3zVCKq57qu2F8dT7NIa6f.jpg"', html)
        self.assertIn('src="https://image.tmdb.org/t/p/w1280/8ZTVqvKDQ8emSGUEMjsS4yHAwrp.jpg"', html)
        self.assertIn('alt="Poster for Inception"', html)
        self.assertIn('data-fallback="/static/film-reel.svg"', html)
        self.assertIn('title="8.364">8.4</span>', html)
        self.assertIn('type="button" class="exact-value" data-exact="8.364"', html)
        self.assertIn('aria-label="8.4; exact value 8.364"', html)
        # Missing or malformed paths never reach TMDB: plain header, local placeholder.
        for poster in (None, 'javascript:alert(1)', '/../../x.jpg'):
            self.movie.update(poster_path=poster, backdrop_path=poster)
            html = self.client.get('/movies/27205').get_data(as_text=True)
            self.assertNotIn('image.tmdb.org', html)
            self.assertNotIn('has-backdrop', html)
            self.assertIn('src="/static/film-reel.svg"', html)

    def test_utc_date_and_pre1970_dates(self):
        self.assertEqual(utc_date(datetime(1901, 1, 2)), '1901-01-02')
        self.assertEqual(utc_date(datetime(2010, 7, 15, 1, tzinfo=timezone(timedelta(hours=8)))), '2010-07-14')
        self.movie['release_date']=datetime(1901, 1, 2)
        self.assertIn(b'1901-01-02', self.client.get('/movies/27205').data)

    def test_keywords_and_raw_source_are_not_split_or_trimmed(self):
        self.movie['keywords']['source_text']='  NA, null; dreams\nrescue  '
        response=self.client.get('/movies/27205')
        self.assertIn(b'  NA, null; dreams\nrescue  ', response.data)
        self.assertIn(b'> Action </dd>', response.data)

    def test_ambiguous_companies_do_not_become_relationships(self):
        self.movie['production_companies']=[]
        self.movie['source']['production_companies_raw']='Company A, Company B'
        self.movie['source']['company_parse']={"status":"AMBIGUOUS", "reason":"unresolved_comma_without_space", "source_row":Int64(16095)}
        response=self.client.get('/movies/27205')
        self.assertIn(b'No accepted company associations recorded', response.data)
        self.assertIn(b'The source company text is ambiguous', response.data)
        self.assertIn(b'Company A, Company B', response.data)
        self.assertNotIn(b'class="profile-label">Company A', response.data)
        self.assertIn(b'16,095', response.data)

    def test_dataset_and_query_text_are_escaped(self):
        malicious='<script>alert("x")</script>'
        self.movie.update(title=malicious, original_title=malicious, tagline=malicious, overview=malicious,
                          imdb_id=malicious, homepage='javascript:alert(1)')
        self.movie['genres'][0]['name']=malicious
        self.movie['source']['production_companies_raw']=malicious
        self.movie['source']['company_parse']['reason']=malicious
        response=self.client.get('/movies/27205', query_string={'q': malicious})
        self.assertNotIn(b'<script>', response.data)
        self.assertIn(b'&lt;script&gt;', response.data)
        self.assertNotIn(b'href="javascript:', response.data)

    def test_configuration_and_driver_errors_are_sanitized(self):
        errors=[DatabaseConfigurationError('secret-sentinel'), InvalidURI('secret-sentinel'),
                InvalidName('secret-sentinel'), ServerSelectionTimeoutError('secret-sentinel'),
                OperationFailure('secret-sentinel', code=13), ExecutionTimeout('secret-sentinel', code=50)]
        for error in errors:
            with self.subTest(error=type(error).__name__):
                self.database.side_effect=error
                response=self.client.get('/movies/27205')
                self.assertEqual(response.status_code, 503)
                self.assertIn(b'Movie profile unavailable', response.data)
                self.assertNotIn(b'secret-sentinel', response.data)
                self.assertEqual(self.client.get('/').status_code, 200)

    def test_query_failure_does_not_close_shared_client(self):
        self.find_one.side_effect=OperationFailure('secret-sentinel', code=13)
        self.assertEqual(self.client.get('/movies/27205').status_code, 503)
        self.database.return_value.client.close.assert_not_called()
        self.find_one.side_effect=None
        self.assertEqual(self.client.get('/movies/27205').status_code, 200)

    def test_profile_does_not_mutate_document(self):
        original=deepcopy(self.movie)
        self.assertEqual(self.client.get('/movies/27205').status_code, 200)
        self.assertEqual(self.movie, original)

    def test_profile_rejects_write_methods(self):
        for method in ('post','put','patch','delete'):
            self.assertEqual(getattr(self.client,method)('/movies/27205').status_code, 405)
        self.database.assert_not_called()


if __name__ == '__main__':
    unittest.main()
