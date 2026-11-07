// ======================================
// ใช้ในชีต: =GET_X_FOLLOWERS_V2(A2)   (A2 = username หรือ @username ของ X)
// คืนค่า: จำนวน followers (integer)
// ======================================

var API_BASE_X_FOLLOWERS = "https://api-tiktok-v2.vercel.app";

function _cacheGet_xfollowers_(key) {
  return CacheService.getScriptCache().get(key);
}

function _cachePut_xfollowers_(key, value, ttl) {
  CacheService.getScriptCache().put(key, value, ttl);
}

function _backoffFetch_xfollowers_(url, options, maxRetries) {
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

function GET_X_FOLLOWERS_V2(username) {
  if (!username) return "";

  username = String(username).trim().replace(/^@/, "");
  var cacheKey = "xfollowers::" + username.toLowerCase();

  var cached = _cacheGet_xfollowers_(cacheKey);
  if (cached !== null) return Number(cached);

  var url = API_BASE_X_FOLLOWERS + "/api/x/followers?username=" + encodeURIComponent(username);

  try {
    var resp = _backoffFetch_xfollowers_(url, { method: "get", muteHttpExceptions: true }, 3);
    if (!resp || resp.getResponseCode() !== 200) return "";

    var data = JSON.parse(resp.getContentText());

    if (data && data.success && typeof data.followers_int === "number") {
      _cachePut_xfollowers_(cacheKey, String(data.followers_int), 600);
      return data.followers_int;
    }

    return "";
  } catch (e) {
    return "";
  }
}
