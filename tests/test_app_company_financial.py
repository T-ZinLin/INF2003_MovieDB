"""Stage 4C-2 query, presentation and failure contracts."""

from datetime import date
from decimal import Decimal
import json
from pathlib import Path
import re
import sqlite3
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

import mysql.connector

from app import create_app
from app.analytics import COMPANY_SQL, FINANCIAL_SQL

ROOT = Path(__file__).resolve().parents[1]


class QueryContracts(unittest.TestCase):
    def test_queries_match_stage_two_selects(self):
        for name, query in (("company_comparisons", COMPANY_SQL), ("financial_year_analysis", FINANCIAL_SQL)):
            script = (ROOT / "sql/queries" / (name + ".sql")).read_text()
            original = script.split(f"PREPARE {name} FROM '")[1].split("';")[0]
            actual = query
            self.assertEqual(actual.split(), original.replace("''", "'").replace("?", "%s").split())

    def test_accepted_links_rank_first_and_preserve_unknown_metrics(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.executescript("""
            CREATE TABLE Production_Company(company_id, name);
            CREATE TABLE Movie_Company(company_id, movie_id);
            CREATE TABLE Movie(movie_id, release_date, popularity, vote_count, vote_average,status TEXT DEFAULT 'Released');
            INSERT INTO Production_Company VALUES (3,'C'), (2,'B'), (1,'A'), (4,'Unlinked');
            INSERT INTO Movie_Company VALUES (2,1), (2,2), (3,2), (1,1);
            INSERT INTO Movie(movie_id,release_date,popularity,vote_count,vote_average) VALUES (1,'1980-01-01',NULL,1000,NULL), (2,'1990-01-01',0,1000,8);
        """)
        rows = db.execute(COMPANY_SQL.replace("%s", "?").replace(" USE INDEX (idx_movie_status_release)", "").replace(" USE INDEX (idx_movie_popularity)", ""), (1, 5)).fetchall()
        self.assertEqual([(r["company_id"], r["movie_count"]) for r in rows], [(2,2),(1,1),(3,1)])
        first = rows[0]
        self.assertEqual((first["dated_movie_count"], first["undated_movie_count"]), (2, 0))
        self.assertEqual((first["avg_rating"], first["rated_movie_count"]), (8, 1))
        self.assertEqual(rows[1]["first_release_date"], "1980-01-01")
        self.assertIsNone(rows[1]["avg_rating"])
        self.assertIsNone(rows[1]["avg_popularity"])

    def test_financial_view_independent_coverage_and_unweighted_pair_ratios(self):
        # Small exact binary fractions exercise the view semantics in memory.
        # Decimal scale and database-specific types are checked separately.
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.create_function("YEAR", 1, lambda d: int(d[:4]) if d else None)
        db.execute("CREATE TABLE Movie(movie_id INTEGER PRIMARY KEY,release_date TEXT,budget REAL,revenue REAL,vote_count INTEGER DEFAULT 1000,status TEXT DEFAULT 'Released')")
        db.executemany("INSERT INTO Movie(release_date,budget,revenue) VALUES (?,?,?)", [
            ("2018-01-01",100,50), ("2018-01-02",20,40), ("2018-01-01",None,7),
            ("2018-02-01",0,None), ("2019-02-01",None,None), (None,500,50), ("2020-01-01",30,60)])
        source = (ROOT / "sql/views/analytics_views.sql").read_text()
        view = source.split('VIEW `v_financial_year_analytics` AS', 1)[1].split(';',1)[0]
        db.execute("CREATE VIEW v_financial_year_analytics AS " + view)
        a,b = db.execute(FINANCIAL_SQL.replace("%s","?").replace(" USE INDEX (idx_movie_status_release)", "").replace(" USE INDEX (idx_movie_popularity)", ""),('2018-01-01','2020-01-01',20)).fetchall()
        self.assertEqual((a["release_year"], b["release_year"]), (2018,2019))
        self.assertEqual((a["movie_count"], a["budget_known_movie_count"], a["revenue_known_movie_count"]), (4,3,3))
        self.assertEqual((a["positive_pair_movie_count"], a["total_reported_revenue"], a["paired_total_reported_revenue"]), (2,97,90))
        self.assertEqual((a["total_reported_revenue_minus_budget"],a["avg_reported_roi_ratio"]),(-30,0.25))
        self.assertIsNone(b["total_reported_budget"])
        self.assertIsNone(b["avg_reported_roi_ratio"])


class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.client = create_app({"TESTING":True, "MYSQL_USER":"test", "MYSQL_PASSWORD":"test"}).test_client()
        self.connect = self.enterContext(patch("app.db.mysql.connector.connect"))
        self.cursor = self.connect.return_value.cursor.return_value.__enter__.return_value

    def chart(self, html):
        return json.loads(re.search(r'id="release-series">(.*?)</script>',html).group(1))

    def test_switching_to_new_reports_never_connects(self):
        for family in ("company","financial"):
            response = self.client.get("/analytics/" + family + "?run=true")
            self.assertEqual(response.status_code,200)
            for label in ("Genre Trends","Company Analytics","Financial Analytics"):
                self.assertIn(label, response.get_data(as_text=True))
            self.assertNotIn(b"<canvas",response.data)
        self.connect.assert_not_called()

    def test_brand_and_report_link_names_include_visible_words(self):
        html = self.client.get("/analytics/company").get_data(as_text=True)
        brand = re.search(r'<a class="brand".*?</a>', html, re.S)
        report_nav = re.search(r'<nav class="report-nav".*?</nav>', html, re.S)
        self.assertIsNotNone(brand)
        self.assertIsNotNone(report_nav)
        links = [ElementTree.fromstring(brand.group())]
        links.extend(ElementTree.fromstring(report_nav.group()).findall("a"))
        for link in links:
            with self.subTest(href=link.get("href")):
                visible = " ".join(text.strip() for text in link.itertext() if text.strip())
                name = link.get("aria-label", visible)
                self.assertIn(visible.casefold(), name.casefold())

    def test_company_fixed_bound_safe_labels_and_missing_dates(self):
        label = "Long name </script><script>alert(1)</script>"
        self.cursor.fetchall.return_value = [dict(company_name=label, company_id=1234, movie_count=2,
            first_release_date=None, latest_release_date=date(2010,2,1), dated_movie_count=1,
            undated_movie_count=1, popularity_known_movie_count=0, avg_popularity=None,
            rated_movie_count=0, avg_rating=None)]
        response=self.client.post("/analytics/company", data={"limit":"250000"})
        self.cursor.execute.assert_called_once_with(COMPANY_SQL,(1,5))
        html=response.get_data(as_text=True)
        self.assertEqual(self.chart(html), {"companies":[label],"counts":[2]})
        self.assertNotIn(label,html)
        for token in ("Not available","2010-02-01","table-responsive","table below"):
            self.assertIn(token,html)

    def test_financial_chart_payload_preserves_exact_strings_and_nulls_stay_unknown(self):
        row = dict(release_year=2019,movie_count=4,budget_known_movie_count=2,budget_missing_movie_count=2,
            revenue_known_movie_count=3,revenue_missing_movie_count=1,avg_reported_budget=None,
            total_reported_budget=Decimal("900719925474099312345.01"),avg_reported_revenue=None,
            total_reported_revenue=9007199254740993,positive_pair_movie_count=1,paired_total_reported_budget=2,
            paired_total_reported_revenue=1,avg_reported_revenue_minus_budget=-1,total_reported_revenue_minus_budget=-1,
            avg_reported_roi_ratio=Decimal("-0.50000000000000000"))
        self.cursor.fetchall.return_value=[row]
        response=self.client.post("/analytics/financial",data={"year_start":"2018","year_end_exclusive":"2021"})
        self.cursor.execute.assert_called_once_with(FINANCIAL_SQL,(date(2018,1,1),date(2021,1,1),20))
        self.connect.return_value.cursor.assert_called_with(dictionary=True,read_timeout=11)
        html=response.get_data(as_text=True)
        self.assertEqual(self.chart(html),{"years":[2019],"budgetTotals":["900719925474099312345.01"],"revenueTotals":["9007199254740993"]})
        for token in ("900719925474099312345.01","9,007,199,254,740,993","-0.50000000000000000","Not available"):
            self.assertIn(token,html)
        self.assertLess(html.index('Total reported revenue'), html.index('Annual reported amounts'))
        self.assertLess(html.index('Matched-film amounts'), html.index('Reporting coverage by release year'))
        for token in ('not complete industry totals', 'not net profit', 'movies, not monetary amounts',
                      'Revenue may have been earned over several years'):
            self.assertIn(token, html)
        row.update(total_reported_budget=None, total_reported_revenue=0,
                   budget_known_movie_count=0, revenue_known_movie_count=1)
        response=self.client.post('/analytics/financial',data={'year_start':'2018','year_end_exclusive':'2021'})
        self.assertEqual(self.chart(response.get_data(as_text=True)),
                         {'years':[2019], 'budgetTotals':[None], 'revenueTotals':['0']})

    def test_invalid_windows_rejected_before_connecting_and_last_year_included(self):
        for start,end in (("2019","2019"),("2010","2031"),("0999","1000"),("2018'","2021")):
            self.assertEqual(self.client.post("/analytics/financial",data={
                "year_start":start,"year_end_exclusive":end}).status_code,400)
        self.connect.assert_not_called()
        self.cursor.fetchall.return_value=[]
        res=self.client.post("/analytics/financial",data={"year_start":"9999","year_end_exclusive":"10000"})
        self.assertIn(b"No dated releases",res.data)
        self.cursor.execute.assert_called_once_with(FINANCIAL_SQL,(date(9999,1,1),date(2026,11,25),20))

    def test_empty_and_failed_queries_have_no_chart(self):
        for path, data in (("company",{}),("financial",{"year_start":"2018","year_end_exclusive":"2021"})):
            self.cursor.execute.side_effect=None
            self.cursor.fetchall.return_value=[]
            res=self.client.post("/analytics/"+path,data=data)
            self.assertEqual(res.status_code,200)
            self.assertNotIn(b"<canvas",res.data)
            for errno in (3024,1142):
                self.cursor.execute.side_effect=mysql.connector.Error("secret-sentinel",errno=errno)
                res=self.client.post("/analytics/"+path,data=data)
                self.assertEqual(res.status_code,503)
                self.assertNotIn(b"<canvas",res.data)
                self.assertNotIn(b"secret-sentinel",res.data)
