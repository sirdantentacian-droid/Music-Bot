from __future__ import annotations

from bot.player.parse import query_tokens

# title, artist, stream url, page url, art url, duration seconds.
# Keep this aligned with the listening room starter shelf.
SHELF: tuple[tuple[str, str, str, str, str, int], ...] = (
    (
        "Awoke",
        "Groove Cereal",
        "https://archive.org/download/DWK216/01_-_Groove_Cereal_-_Awoke.mp3",
        "https://archive.org/details/DWK216",
        "https://archive.org/services/img/DWK216",
        96,
    ),
    (
        "A Cold Autumn Night",
        "Groove Cereal",
        "https://archive.org/download/DWK216/02_-_Groove_Cereal_-_A_Cold_Autumn_Night.mp3",
        "https://archive.org/details/DWK216",
        "https://archive.org/services/img/DWK216",
        269,
    ),
    (
        "Space In Stereo",
        "Groove Cereal & Esbe",
        "https://archive.org/download/DWK216/03_-_Groove_Cereal_and_Esbe_-_Space_In_Stereo.mp3",
        "https://archive.org/details/DWK216",
        "https://archive.org/services/img/DWK216",
        226,
    ),
    (
        "The Light Between",
        "Tardiss",
        "https://archive.org/download/NS050/04-NS050-Tardiss_The-Light-Between.mp3",
        "https://archive.org/details/NS050",
        "https://archive.org/services/img/NS050",
        183,
    ),
    (
        "Clouds in the Shape of Clouds",
        "Ross Baker",
        "https://archive.org/download/NS050/11-NS050-Ross-Baker_Clouds-in-the-Shape-of-Clouds.mp3",
        "https://archive.org/details/NS050",
        "https://archive.org/services/img/NS050",
        186,
    ),
    (
        "Swing Low",
        "Cocolixe",
        "https://archive.org/download/NS050/03-NS050-Cocolixe_Swing-Low.mp3",
        "https://archive.org/details/NS050",
        "https://archive.org/services/img/NS050",
        200,
    ),
    (
        "K.I.M. (Don't Stop)",
        "Josef Blo",
        "https://archive.org/download/DWK099/Josef_Blo_-_01_-_K.I.M._Dont_Stop.mp3",
        "https://archive.org/details/DWK099",
        "https://archive.org/services/img/DWK099",
        64,
    ),
    (
        "This (Right Here)",
        "Josef Blo",
        "https://archive.org/download/DWK099/Josef_Blo_-_04_-_This_Right_Here.mp3",
        "https://archive.org/details/DWK099",
        "https://archive.org/services/img/DWK099",
        82,
    ),
    (
        "The Gift",
        "Mitochi",
        "https://archive.org/download/DWK038/Mitochi_-_02_-_The_Gift.mp3",
        "https://archive.org/details/DWK038",
        "https://archive.org/services/img/DWK038",
        154,
    ),
    (
        "Kan Do",
        "Mitochi",
        "https://archive.org/download/DWK038/Mitochi_-_01_-_Kan_Do.mp3",
        "https://archive.org/details/DWK038",
        "https://archive.org/services/img/DWK038",
        162,
    ),
)


def match_shelf(query: str) -> tuple[str, str, str, str, str, int] | None:
    tokens = [token for token in query_tokens(query) if token != "the" and len(token) > 1]
    if not tokens:
        return None
    best_score = 0
    best: tuple[str, str, str, str, str, int] | None = None
    needed = max(1, -(-len(tokens) * 6 // 10))
    for row in SHELF:
        title, artist = row[0], row[1]
        haystack = f"{title} {artist}".lower()
        score = sum(1 for token in tokens if token in haystack)
        if score >= needed and score > best_score:
            best_score = score
            best = row
    return best
