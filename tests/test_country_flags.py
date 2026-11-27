"""Flag crosswalk, fallback and country-only rendering contracts."""
import json
from pathlib import Path
import re
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

from app import create_app
from app.country_flags import COUNTRY_FLAGS, country_flag

ROOT = Path(__file__).resolve().parents[1]


class CountryFlagsTests(unittest.TestCase):
    def test_assets_match_verified_registry_ids(self):
        registry = json.loads((ROOT / 'data/audit/lookup_id_registry.json').read_text(encoding='utf-8'))['countries']
        expected = {238: 'us', 111: 'jp', 77: 'fr', 84: 'de', 236: 'gb'}
        for identity, (name, code) in COUNTRY_FLAGS.items():
            self.assertEqual(registry[name], identity)
            self.assertEqual(code, expected[identity])
            asset = ROOT / 'app/static' / country_flag(identity, name)
            svg = ElementTree.parse(asset).getroot()
            self.assertEqual(svg.tag, '{http://www.w3.org/2000/svg}svg')
            self.assertEqual(svg.attrib['viewBox'], '0 0 640 480')

    def test_unknown_and_conflicting_identifiers_never_guess_from_name(self):
        for identity, name in [(9999, 'Japan'), (111, 'France'), ('111', 'Japan'),
                               (None, 'Japan'), (59, 'Czechoslovakia')]:
            self.assertIsNone(country_flag(identity, name))

    def test_country_assets_are_separate_from_unchanged_chart_numbers(self):
        app = create_app({'TESTING': True})
        row = dict(country_id=111, country_name='Japan', movie_count=53526,
                   dated_movie_count=53526, undated_movie_count=0,
                   popularity_known_movie_count=53526, avg_popularity=1)
        with app.test_client() as client, patch('app.routes.association_rows', return_value=[row]):
            html = client.post('/analytics/country').get_data(as_text=True)
        payload = json.loads(re.search(r'id="release-series">(.*?)</script>', html).group(1))
        self.assertEqual(payload, {'labels': ['Japan'], 'counts': [53526]})
        self.assertIn('id="country-flag-assets">["/static/flags/jp.svg"]', html)
        self.assertIn('alt="" data-fallback="remove"', html)
        row.update(country_id=9999)
        with app.test_client() as client, patch('app.routes.association_rows', return_value=[row]):
            html = client.post('/analytics/country').get_data(as_text=True)
        self.assertIn('id="country-flag-assets">[null]', html)
        self.assertNotIn('class="country-flag"', html)
        self.assertIn('Japan', html)

    def test_language_never_gets_country_flags(self):
        row = dict(language_id=111, spoken_language_name='Japanese', movie_count=10,
                   dated_movie_count=10, undated_movie_count=0,
                   popularity_known_movie_count=10, avg_popularity=1)
        with create_app({'TESTING': True}).test_client() as client, patch('app.routes.association_rows', return_value=[row]):
            html = client.post('/analytics/language').get_data(as_text=True)
        self.assertNotIn('country-flag-assets', html)
        self.assertNotIn('class="country-flag"', html)
        self.assertIn('data-chart-kind="lollipop"', html)
