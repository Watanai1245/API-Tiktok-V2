// ======================================
// ใช้ในชีต: =GET_X_POST_STATS_V2(A2)
// คืนค่า 8 คอลัมน์: Reach, Engagement, Views, Like, Reply, Repost, Quote, Bookmark
// รองรับลิงก์ x.com / twitter.com (มี ?s=46&t=... ต่อท้ายได้)
// ======================================

var API_BASE_X_POST = "https://api-tiktok-v2.vercel.app";
var X_POST_EMPTY = ["", "", "", "", "", "", "", ""];

function _cacheGet_xpost_(key) {
  return CacheService.getScriptCache().get(key);
}

function _cachePut_xpost_(key, value, ttl) {
  CacheService.getScriptCache().put(key, value, ttl);
}

function _backoffFetch_xpost_(url, options, maxRetries) {
  var delay = 500;
  for (var i = 0; i < maxRetries; i++) {
    try {
      var resp = UrlFetchApp.fetch(url, options);
      if (resp.getResponseCode() !== 429) return resp;
      Utilities.sleep(delay);
      delay *= 2;
    } catch (e) {
      if (i === maxRetries - 1) throw e;
      Utilities.sleep(delay);
      delay *= 2;
    }
  }
}

function GET_X_POST_STATS_V2(postUrl) {
  if (!postUrl) return [X_POST_EMPTY];

  var cacheKey = "xpost::" + String(postUrl).trim();
  var cached = _cacheGet_xpost_(cacheKey);
  if (cached !== null) return [JSON.parse(cached)];

  var url = API_BASE_X_POST + "/api/x/post?url=" + encodeURIComponent(String(postUrl).trim());

  try {
    var resp = _backoffFetch_xpost_(url, { method: "get", muteHttpExceptions: true }, 3);
    if (!resp || resp.getResponseCode() !== 200) return [X_POST_EMPTY];

    var data = JSON.parse(resp.getContentText());

    if (data && data.success) {
      var result = [
        Number(data.estimated_reach) || 0,
        Number(data.engagement)      || 0,
        Number(data.view)            || 0,
        Number(data.like)            || 0,
        Number(data.reply)           || 0,
        Number(data.repost)          || 0,
        Number(data.quote)           || 0,
        Number(data.bookmark)        || 0
      ];
      _cachePut_xpost_(cacheKey, JSON.stringify(result), 600);
      return [result];
    }

    return [X_POST_EMPTY];
  } catch (e) {
    return [X_POST_EMPTY];
  }
}
