from luciu.names import alike, latin, pick


def test_names_in_latin_letters():
    assert latin("Поморийско езеро") == "Pomoriysko ezero"
    assert latin("Рабиша") == "Rabisha"
    assert latin("Κερκίνη") == "Kerkini"
    assert latin("Λίμνη Βουλιαγμένης") == "Limni Vouliagmenis"
    assert latin("Țăndărei") == "Țăndărei"


def test_the_lake_wins_over_its_bays():
    malaren = [("wikidata", "Albysjön", 40), ("wikidata", "Mälaren", 900), ("geonames", "Mälaren", 700), ("geonames", "Lillsjön", 1500)]
    assert pick(malaren) == "Mälaren"
    assert pick(malaren, "Malaren") == "Mälaren"
    assert pick([("wikidata", "Lago di Garlate", 300), ("wikidata", "Lago di Como", 90)], "Como") == "Lago di Como"
    assert pick([("geonames", "Vik", 10), ("geonames", "Storsjön", 800)]) == "Storsjön"
    assert pick([("osm", "Iezerul Călărași", 5), ("geonames", "Lacul Cuza Vodă", 500)]) == "Iezerul Călărași"


def test_generic_words_do_not_make_lakes_alike():
    assert alike("Lago di Como", "Como")
    assert not alike("Lacul Saon", "Lacul Rotund")
