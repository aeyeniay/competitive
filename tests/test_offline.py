"""Tests without external services."""
import unittest
from datetime import datetime
from unittest.mock import MagicMock, patch

from execution import agent_tools, generate_embeddings, scrape

ARTICLE = "Adobe announced a new product on January 21, 2026. " * 5
CUTOFF = datetime(2026, 1, 1)


class SqlCheck(unittest.TestCase):
    def test_accepts_single_select(self):
        self.assertEqual(agent_tools.check_sql(" SELECT 1; "), "SELECT 1")
        self.assertTrue(agent_tools.check_sql("select * from news where title ilike '%update%'"))

    def test_rejects_other_statements(self):
        for query in ("delete from news", "select 1; drop table news", ""):
            with self.assertRaises(ValueError):
                agent_tools.check_sql(query)

    def test_error_is_returned_to_the_agent(self):
        self.assertIn("Only SELECT", agent_tools.run_sql_query("drop table news"))


class News(unittest.TestCase):
    def row(self, **changes):
        item = {"url": "https://news.example.com/news/2026/01/launch", "markdown": ARTICLE, "title": "Launch", **changes}
        return scrape.news_row(item, "Example", CUTOFF)

    def test_article(self):
        row = self.row()
        self.assertEqual((row["company_name"], row["date"]), ("Example", "2026-01-21"))

    def test_skips_other_pages(self):
        self.assertIsNone(self.row(url="https://news.example.com/news"))
        self.assertIsNone(self.row(url="https://news.example.com/2026/01/a.pdf?x=1"))
        self.assertIsNone(self.row(markdown="short"))
        self.assertIsNone(self.row(markdown=ARTICLE.replace("2026", "2024")))

    def test_dates(self):
        self.assertEqual(scrape.find_date("on 2026-02-03", ""), datetime(2026, 2, 3))
        self.assertEqual(scrape.find_date("on 02/03/2026", ""), datetime(2026, 2, 3))
        self.assertEqual(scrape.find_date("no date", "https://x.com/2026/05/a"), datetime(2026, 5, 1))
        self.assertIsNone(scrape.find_date("Version 99/99/2026", "https://x.com/a"))


class Comments(unittest.TestCase):
    def test_comments_are_matched_with_posts(self):
        db = MagicMock()
        db.table().select().execute().data = [{"id": 7, "post_url": "https://www.instagram.com/p/ABC/"}]
        items = [
            {"id": "c1", "postUrl": "https://www.instagram.com/p/ABC?x=1", "text": "Nice"},
            {"id": "c2", "postUrl": "https://www.instagram.com/p/OTHER/", "text": "?"},
        ]
        with patch.object(scrape, "get_supabase_client", return_value=db), patch.object(
            scrape, "run_actor", return_value=items
        ), patch.object(scrape, "save_rows") as save:
            scrape.scrape_comments(50)
        rows = save.call_args[0][1]
        self.assertEqual([(r["comment_id"], r["post_id"]) for r in rows], [("c1", 7)])


class Embeddings(unittest.TestCase):
    def test_text(self):
        self.assertEqual(generate_embeddings.build_text({"title": "A", "description": None}, ["title", "description"], 10), "A")
        self.assertEqual(generate_embeddings.build_text({"caption": "abcdef"}, ["caption"], 3), "abc")


if __name__ == "__main__":
    unittest.main()
