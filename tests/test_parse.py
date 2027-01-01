import unittest

from bot.player.parse import (
    format_duration,
    host_blocked,
    humanize_filename,
    kid_safe,
    parse_duration,
    query_tokens,
)


class ParseTests(unittest.TestCase):
    def test_duration_seconds_and_clock(self) -> None:
        self.assertEqual(parse_duration("240.9"), 241)
        self.assertEqual(parse_duration("01:36"), 96)
        self.assertEqual(parse_duration("4:29"), 269)
        self.assertEqual(parse_duration("1:02:03"), 3723)
        self.assertIsNone(parse_duration(""))
        self.assertIsNone(parse_duration("nope"))

    def test_format_duration(self) -> None:
        self.assertEqual(format_duration(96), "1:36")
        self.assertEqual(format_duration(3723), "1:02:03")
        self.assertEqual(format_duration(None), "?:??")

    def test_tokens_drop_operators(self) -> None:
        self.assertEqual(query_tokens("Cold AND Autumn!"), ["cold", "autumn"])

    def test_blocked_hosts(self) -> None:
        self.assertTrue(host_blocked("open.spotify.com"))
        self.assertTrue(host_blocked("youtu.be"))
        self.assertFalse(host_blocked("archive.org"))

    def test_kid_safe_and_filenames(self) -> None:
        self.assertFalse(kid_safe("Get Stoned"))
        self.assertTrue(kid_safe("The Light Between"))
        self.assertEqual(humanize_filename("04-NS050-Tardiss_The-Light-Between.mp3"), "04-NS050-Tardiss The-Light-Between")


if __name__ == "__main__":
    unittest.main()
