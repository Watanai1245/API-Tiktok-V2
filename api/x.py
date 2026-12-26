import re
import requests
from datetime import datetime, timedelta, timezone
from flask import request, jsonify

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
TWEET_RE = re.compile(r"(?:x|twitter)\.com/(?:#!/)?([^/?#]+)/status(?:es)?/(\d+)", re.I)
THAI_TZ = timezone(timedelta(hours=7))  # post dates are shown as Thai local dates
HANDLE_RE = re.compile(r"^[A-Za-z0-9_]{1,15}$")


def parse_tweet_url(value):
    """Return (username, tweet_id) from an x.com / twitter.com status URL."""
    m = TWEET_RE.search(value or "")
    return (m.group(1), m.group(2)) if m else (None, None)


def fmt_date(dt):
    return dt.astimezone(THAI_TZ).strftime("%d/%m/%Y")


def fetch_tweet(username, tweet_id):
    """Free sources: fxtwitter (full stats), fallback to Twitter syndication CDN.
    Returns None only when the post is really missing; raises when the sources are down."""
    missing = False
    try:
        r = requests.get(
            f"https://api.fxtwitter.com/{username}/status/{tweet_id}",
            headers=HEADERS, timeout=10,
        )
        missing = r.status_code == 404
        if r.status_code == 200:
            t = r.json().get("tweet")
            if t:
                author = t.get("author") or {}
                return {
                    "tweet_id": tweet_id,
                    "author": author.get("screen_name") or username,
                    "posted_at": fmt_date(datetime.fromtimestamp(t["created_timestamp"], tz=timezone.utc)),
                    "view": t.get("views") or 0,
                    "like": t.get("likes") or 0,
                    "reply": t.get("replies") or 0,
                    "repost": t.get("retweets") or 0,
                    "quote": t.get("quotes") or 0,
                    "bookmark": t.get("bookmarks") or 0,
                    "text": t.get("text"),
                    "source": "fxtwitter",
                }
    except (requests.RequestException, ValueError, KeyError):
        pass

    # Fallback: no views / bookmarks / quotes available here
    r = requests.get(
        "https://cdn.syndication.twimg.com/tweet-result",
        params={"id": tweet_id, "token": "a"}, headers=HEADERS, timeout=10,
    )
    if r.status_code != 200:
        if missing:
            return None
        raise RuntimeError("X source unavailable")
    t = r.json()
    created = datetime.strptime(t["created_at"], "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc)
    return {
        "tweet_id": tweet_id,
        "author": (t.get("user") or {}).get("screen_name") or username,
        "posted_at": fmt_date(created),
        "view": None,
        "like": t.get("favorite_count") or 0,
        "reply": t.get("conversation_count") or 0,
        "repost": 0,
        "quote": 0,
        "bookmark": 0,
        "text": t.get("text"),
        "source": "syndication",
    }


def fetch_user(username):
    r = requests.get(f"https://api.fxtwitter.com/{username}", headers=HEADERS, timeout=10)
    if r.status_code != 200:
        return None
    return r.json().get("user")


def _tweet_from_request():
    value = (request.args.get("url") or "").strip()
    if not value:
        return None, None, (jsonify({"success": False, "error": "url is required"}), 400)
    username, tweet_id = parse_tweet_url(value)
    if not tweet_id:
        return None, None, (jsonify({"success": False, "error": "Invalid X post URL"}), 400)
    return username, tweet_id, None


def x_post_route():
    username, tweet_id, err = _tweet_from_request()
    if err:
        return err
    try:
        t = fetch_tweet(username, tweet_id)
        if not t:
            return jsonify({"success": False, "error": "Post not found or not accessible"}), 404
        engagement = t["like"] + t["reply"] + t["repost"] + t["quote"] + t["bookmark"]
        view = t["view"]
        return jsonify({
            "success": True,
            **{k: t[k] for k in ("tweet_id", "author", "posted_at")},
            "view": view,
            "estimated_reach": int(view / 1.5) if view else None,
            "engagement": engagement,
            **{k: t[k] for k in ("like", "reply", "repost", "quote", "bookmark")},
            "source": t["source"],
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


def x_date_route():
    username, tweet_id, err = _tweet_from_request()
    if err:
        return err
    try:
        t = fetch_tweet(username, tweet_id)
        if not t:
            return jsonify({"success": False, "error": "Post not found or not accessible"}), 404
        return jsonify({"success": True, "tweet_id": tweet_id, "posted_at": t["posted_at"]})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


def _username_arg():
    return (request.args.get("username") or "").strip().lstrip("@")


def x_followers_route():
    username = _username_arg()
    if not username:
        return jsonify({"success": False, "error": "username required"}), 400
    if not HANDLE_RE.match(username):
        return jsonify({"success": False, "error": "Invalid username"}), 400
    try:
        u = fetch_user(username)
        if not u:
            return jsonify({"success": False, "error": "User not found"}), 404
        return jsonify({
            "success": True,
            "username": u.get("screen_name") or username,
            "followers_int": u.get("followers"),
            "following_int": u.get("following"),
            "likes_int": u.get("likes"),
            "post_count": u.get("tweets"),
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


def x_avatar_route():
    username = _username_arg()
    if not username:
        return jsonify({"success": False, "error": "username required"}), 400
    if not HANDLE_RE.match(username):
        return jsonify({"success": False, "error": "Invalid username"}), 400
    try:
        u = fetch_user(username)
        if not u:
            return jsonify({"success": False, "error": "User not found"}), 404
        avatar = re.sub(r"_(normal|200x200)(?=\.\w+$)", "_400x400", u.get("avatar_url") or "")
        return jsonify({"success": True, "username": u.get("screen_name") or username, "avatar_url": avatar})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500
