from app.services.evidence import evidence_blocks


def test_coordinates_convert_origin_and_reject_invalid_rectangles():
    data = {
        "json_content": {
            "pages": {"1": {"size": {"width": 100, "height": 200}}},
            "texts": [
                {
                    "self_ref": "#/texts/0",
                    "text": "证明",
                    "prov": [
                        {
                            "page_no": 1,
                            "bbox": {
                                "l": 10,
                                "t": 180,
                                "r": 60,
                                "b": 160,
                                "coord_origin": "BOTTOMLEFT",
                            },
                        },
                        {
                            "page_no": 1,
                            "bbox": {
                                "l": 10,
                                "t": 20,
                                "r": 60,
                                "b": 40,
                                "coord_origin": "TOPLEFT",
                            },
                        },
                        {
                            "page_no": 1,
                            "bbox": {
                                "l": -2,
                                "t": 20,
                                "r": 60,
                                "b": 40,
                                "coord_origin": "TOPLEFT",
                            },
                        },
                        {
                            "page_no": 2,
                            "bbox": {
                                "l": 0,
                                "t": 0,
                                "r": 20,
                                "b": 20,
                                "coord_origin": "TOPLEFT",
                            },
                        },
                    ],
                },
            ],
        }
    }
    blocks = evidence_blocks(data)
    assert len(blocks) == 2
    assert blocks[0]["rect"] == {"x": 0.1, "y": 0.1, "width": 0.5, "height": 0.1}
    assert blocks[0]["rect"] == blocks[1]["rect"]
    assert blocks[0]["id"] != blocks[1]["id"]
