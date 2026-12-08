(function () {
  "use strict";

  if (window.__NEXUS_AI_WIDGET_LOADED__) return;
  window.__NEXUS_AI_WIDGET_LOADED__ = true;

  var currentScript = document.currentScript || (function () {
    var scripts = document.getElementsByTagName("script");
    return scripts[scripts.length - 1];
  })();

  var scriptSrc = currentScript ? currentScript.src : "";
  var defaultHost = "http://localhost:3000";
  var host = scriptSrc ? new URL(scriptSrc).origin : defaultHost;
  var tenantId = currentScript ? currentScript.getAttribute("data-tenant") || "store-alpha" : "store-alpha";

  // 1. Floating Greeting Bubble (Warm & Adorable)
  var greeting = document.createElement("div");
  greeting.id = "nexus-chat-greeting";
  greeting.style.cssText = [
    "position: fixed !important",
    "bottom: 30px !important",
    "right: 98px !important",
    "background: #ffffff !important",
    "color: #0f172a !important",
    "padding: 10px 34px 10px 14px !important",
    "border-radius: 16px 16px 4px 16px !important",
    "box-shadow: 0 12px 32px rgba(15, 23, 42, 0.18) !important",
    "border: 1px solid #e2e8f0 !important",
    "font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif !important",
    "font-size: 13px !important",
    "font-weight: 600 !important",
    "line-height: 1.35 !important",
    "z-index: 2147483645 !important",
    "cursor: pointer !important",
    "opacity: 0 !important",
    "transform: translateY(8px) scale(0.96) !important",
    "transition: all 0.28s cubic-bezier(0.16, 1, 0.3, 1) !important",
    "max-width: 245px !important",
    "display: none !important",
  ].join(";");
  greeting.innerHTML =
    '<span>👋 Hi! Need bike sizing or order help? <span style="color:#2563eb;">Ask Aria →</span></span>' +
    '<button id="nexus-greeting-close" aria-label="Dismiss" style="position:absolute;top:6px;right:8px;background:none;border:none;color:#94a3b8;font-size:15px;cursor:pointer;line-height:1;padding:2px 4px;">×</button>';

  // 2. Floating Launcher Button
  var button = document.createElement("button");
  button.id = "nexus-chat-launcher";
  button.setAttribute("aria-label", "Open Store AI Assistant");
  button.style.cssText = [
    "position: fixed !important",
    "bottom: 24px !important",
    "right: 24px !important",
    "width: 62px !important",
    "height: 62px !important",
    "border-radius: 50% !important",
    "background: linear-gradient(135deg, #1e1b4b, #3730a3) !important",
    "box-shadow: 0 10px 28px rgba(30, 27, 75, 0.35) !important",
    "border: 2px solid rgba(255,255,255,0.25) !important",
    "cursor: pointer !important",
    "z-index: 2147483647 !important",
    "display: flex !important",
    "align-items: center !important",
    "justify-content: center !important",
    "transition: all 0.25s cubic-bezier(0.16, 1, 0.3, 1) !important",
    "outline: none !important",
    "padding: 0 !important",
  ].join(";");

  var iconSvg = [
    '<svg id="nexus-icon-open" width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="#ffffff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">',
    '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"></path>',
    '</svg>',
    '<svg id="nexus-icon-close" style="display:none;" width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="#ffffff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">',
    '<line x1="18" y1="6" x2="6" y2="18"></line>',
    '<line x1="6" y1="6" x2="18" y2="18"></line>',
    '</svg>',
  ].join("");
  button.innerHTML = iconSvg;

  var badge = document.createElement("span");
  badge.style.cssText = [
    "position: absolute !important",
    "top: 2px !important",
    "right: 2px !important",
    "width: 14px !important",
    "height: 14px !important",
    "background-color: #10b981 !important",
    "border-radius: 50% !important",
    "border: 2px solid #ffffff !important",
  ].join(";");
  button.appendChild(badge);

  // 3. Floating Chat Iframe Container
  var iframeContainer = document.createElement("div");
  iframeContainer.id = "nexus-chat-container";
  iframeContainer.style.cssText = [
    "position: fixed !important",
    "bottom: 98px !important",
    "right: 24px !important",
    "width: 420px !important",
    "height: 640px !important",
    "max-width: calc(100vw - 32px) !important",
    "max-height: calc(100vh - 122px) !important",
    "border-radius: 24px !important",
    "box-shadow: 0 24px 60px rgba(0, 0, 0, 0.38) !important",
    "border: 1px solid rgba(255, 255, 255, 0.14) !important",
    "overflow: hidden !important",
    "z-index: 2147483646 !important",
    "display: none !important",
    "opacity: 0 !important",
    "transform: scale(0.95) translateY(12px) !important",
    "transition: all 0.25s cubic-bezier(0.16, 1, 0.3, 1) !important",
  ].join(";");

  var iframe = document.createElement("iframe");
  iframe.src = host + "/chat?embed=1&tenant=" + encodeURIComponent(tenantId);
  iframe.style.cssText = [
    "width: 100% !important",
    "height: 100% !important",
    "border: none !important",
    "background: #070A12 !important",
  ].join(";");
  iframe.setAttribute("allow", "clipboard-read; clipboard-write");

  iframeContainer.appendChild(iframe);

  var isOpen = false;
  var greetingDismissed = false;

  function hideGreeting() {
    greeting.style.opacity = "0";
    greeting.style.transform = "translateY(8px) scale(0.96)";
    setTimeout(function () {
      greeting.style.display = "none";
    }, 220);
  }

  function setChatOpen(open) {
    isOpen = open;
    var openIcon = document.getElementById("nexus-icon-open");
    var closeIcon = document.getElementById("nexus-icon-close");

    if (isOpen) {
      hideGreeting();
      iframeContainer.style.display = "block";
      setTimeout(function () {
        iframeContainer.style.opacity = "1";
        iframeContainer.style.transform = "scale(1) translateY(0)";
      }, 10);
      button.style.transform = "scale(0.95)";
      if (openIcon) openIcon.style.display = "none";
      if (closeIcon) closeIcon.style.display = "block";
      badge.style.display = "none";
    } else {
      iframeContainer.style.opacity = "0";
      iframeContainer.style.transform = "scale(0.95) translateY(12px)";
      setTimeout(function () {
        iframeContainer.style.display = "none";
      }, 250);
      button.style.transform = "scale(1)";
      if (openIcon) openIcon.style.display = "block";
      if (closeIcon) closeIcon.style.display = "none";
    }
  }

  button.addEventListener("click", function () {
    setChatOpen(!isOpen);
  });

  greeting.addEventListener("click", function (e) {
    if (e.target && e.target.id === "nexus-greeting-close") {
      greetingDismissed = true;
      hideGreeting();
      return;
    }
    setChatOpen(true);
  });

  button.addEventListener("mouseenter", function () {
    if (!isOpen) button.style.transform = "scale(1.08) translateY(-2px)";
  });
  button.addEventListener("mouseleave", function () {
    if (!isOpen) button.style.transform = "scale(1)";
  });

  // Public helper so storefront links/buttons can open chat with a pre-filled prompt
  var iframeReady = false;
  var pendingQuery = null;

  function dispatchQuery(query) {
    if (!query || !iframe.contentWindow) return;
    iframe.contentWindow.postMessage({ type: "NEXUS_SEND_QUERY", query: query }, host);
  }

  window.addEventListener("message", function (event) {
    if (event.origin !== host) return;
    if (event.data && event.data.type === "NEXUS_CHAT_READY") {
      iframeReady = true;
      if (pendingQuery) {
        var q = pendingQuery;
        pendingQuery = null;
        dispatchQuery(q);
      }
    }
  });

  window.NexusChat = {
    open: function () {
      setChatOpen(true);
    },
    openWithQuery: function (query) {
      setChatOpen(true);
      if (!query) return;
      if (iframeReady) {
        setTimeout(function () {
          dispatchQuery(query);
        }, 120);
      } else {
        pendingQuery = query;
        setTimeout(function () {
          if (pendingQuery && iframe.contentWindow) {
            var q = pendingQuery;
            pendingQuery = null;
            dispatchQuery(q);
          }
        }, 1500);
      }
    },
  };

  function init() {
    document.body.appendChild(iframeContainer);
    document.body.appendChild(greeting);
    document.body.appendChild(button);

    setTimeout(function () {
      if (!isOpen && !greetingDismissed) {
        greeting.style.display = "block";
        setTimeout(function () {
          greeting.style.opacity = "1";
          greeting.style.transform = "translateY(0) scale(1)";
        }, 20);
      }
    }, 1200);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
