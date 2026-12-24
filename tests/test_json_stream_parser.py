from app.services.json_stream_parser import TopLevelJSONStreamParser


def test_sections_are_emitted_as_soon_as_they_are_complete():
    parser = TopLevelJSONStreamParser()
    fragments = [
        '{"climate_interpretations":[{"period_days":7,',
        '"interpretation":"Media de 27 °C, {normal}."}]',
        ',"scientific_evidence":"Disponible."',
        ',"recommendations":[{"action":"Inspeccionar hojas"}]}',
    ]
    completed = [section for fragment in fragments for section in parser.feed(fragment)]
    parser.finish()

    assert completed == [
        ("climate_interpretations", [{"period_days": 7, "interpretation": "Media de 27 °C, {normal}."}]),
        ("scientific_evidence", "Disponible."),
        ("recommendations", [{"action": "Inspeccionar hojas"}]),
    ]
