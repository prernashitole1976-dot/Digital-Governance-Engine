/**
 * background.js — Service Worker (Manifest V3)
 * =============================================
 * Handles:
 *  - Periodic token validation alarm (every 30 minutes)
 *  - Badge update showing pending request count
 *  - Message relay from popup to keep API calls off-thread if needed
 */

const BASE_URL = "http://localhost:8000"; // Must match popup.js

// ── ALARM: Periodic health check ─────────────────────────────────────────────
chrome.runtime.onInstalled.addListener(() => {
  // Create a repeating alarm every 30 minutes
  chrome.alarms.create("healthCheck", { periodInMinutes: 30 });
  console.log("[GovEngine] Extension installed. Health check alarm set.");
});

chrome.alarms.onAlarm.addListener(async (alarm) => {
  if (alarm.name !== "healthCheck") return;

  const { dge_token } = await chrome.storage.local.get("dge_token");
  if (!dge_token) return;

  try {
    const res = await fetch(`${BASE_URL}/api/users/me`, {
      headers: { Authorization: `Bearer ${dge_token}` },
    });

    if (res.status === 401) {
      // Token expired — clear it so popup shows login
      await chrome.storage.local.remove("dge_token");
      chrome.action.setBadgeText({ text: "!" });
      chrome.action.setBadgeBackgroundColor({ color: "#ff6b35" });
    } else {
      // All good
      chrome.action.setBadgeText({ text: "" });
    }
  } catch {
    // Network error — leave badge blank rather than confuse user
  }
});

// ── MESSAGE RELAY ─────────────────────────────────────────────────────────────
/**
 * The popup can send messages to this background worker
 * if it needs to run API calls even when the popup is closed.
 * Example: background fetch for notifications.
 *
 * Usage from popup:
 *   chrome.runtime.sendMessage({ type: "FETCH_STATS" }, response => { ... });
 */
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message.type === "FETCH_STATS") {
    chrome.storage.local.get("dge_token", async ({ dge_token }) => {
      if (!dge_token) return sendResponse({ error: "Not logged in" });

      try {
        const [summaryRes, requestsRes] = await Promise.all([
          fetch(`${BASE_URL}/api/analytics/summary`,     { headers: { Authorization: `Bearer ${dge_token}` } }),
          fetch(`${BASE_URL}/api/users/me/requests`,     { headers: { Authorization: `Bearer ${dge_token}` } }),
        ]);

        const summary  = await summaryRes.json();
        const requests = await requestsRes.json();

        sendResponse({ summary, requests });
      } catch (e) {
        sendResponse({ error: e.message });
      }
    });

    return true; // Keep message channel open for async sendResponse
  }
});
