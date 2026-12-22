from luciu.names import latin


def test_names_in_latin_letters():
    assert latin("Поморийско езеро") == "Pomoriysko ezero"
    assert latin("Рабиша") == "Rabisha"
    assert latin("Κερκίνη") == "Kerkini"
    assert latin("Λίμνη Βουλιαγμένης") == "Limni Vouliagmenis"
    assert latin("Țăndărei") == "Țăndărei"
