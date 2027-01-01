import unittest

from bot.player.featured import match_shelf


class ShelfTests(unittest.TestCase):
    def test_finds_song_title(self) -> None:
        found = match_shelf("cold autumn")
        self.assertIsNotNone(found)
        assert found is not None
        self.assertEqual(found[0], "A Cold Autumn Night")

    def test_finds_artist(self) -> None:
        found = match_shelf("mitochi")
        self.assertIsNotNone(found)
        assert found is not None
        self.assertEqual(found[1], "Mitochi")

    def test_misses_unknown(self) -> None:
        self.assertIsNone(match_shelf("zzzz-not-a-song"))


if __name__ == "__main__":
    unittest.main()
