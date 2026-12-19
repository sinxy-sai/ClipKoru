import json

from clipkoru.extract import tweet_post
from clipkoru.links import parse_link


def test_unified_card_keeps_photo_and_video_once():
    photo = {"type": "photo", "media_url_https": "https://pbs.twimg.com/a.jpg"}
    video = {
        "type": "video",
        "media_url_https": "https://pbs.twimg.com/b.jpg",
        "video_info": {
            "variants": [
                {"url": "https://video.twimg.com/640x360/file.mp4", "content_type": "video/mp4"}
            ]
        },
    }
    card = json.dumps({"media_entities": {"a": photo, "b": video}})
    status = {
        "text": "演示",
        "extended_entities": {"media": [photo]},
        "card": {"binding_values": {"unified_card": {"string_value": card}}},
    }
    post = tweet_post(parse_link("https://x.com/example/status/1234567890"), status)
    assert len(post.images) == len(post.clips) == 1
    assert post.clips[0].choose().height == 360
