/*
 * ai-os embedded chat loader. Put on another site's page:
 *
 *   <script src="https://ai-os.example.com/static/embed.js" data-embed="qms-helpdesk" async></script>
 *
 * Attributes:
 *   data-embed      the embedded chat's name (required)
 *   data-target     a CSS selector: the chat fills that element instead of a floating button
 *   data-height     the inline chat's height (default 640px)
 *   data-label      the floating button's title
 *   data-color      the floating button's colour (#rrggbb)
 *   data-position   "right" or "left"
 *                   (these three default to the embedded chat's appearance settings)
 *   data-ctx-<name> a value for the agent, as ctx_<name> in the frame's address
 *   data-page       "off" to not send the page's address and title
 *   data-origin     where ai-os is, for a copy of this script inline in the page
 *                   (without src): https://ai-os.example.com
 *
 * The page's address and title go to the frame as page_url and page_title, with the
 * data-ctx values, once the frame says it is ready. ai-os keeps only the values the
 * embedded chat declares, and only from the sites it allows.
 */
(function () {
  "use strict";
  var script =
    document.currentScript ||
    Array.prototype.slice.call(document.querySelectorAll('script[src*="/static/embed.js"]')).pop();
  if (!script) return;
  // Copied into the page as an inline script, it has no src: data-origin says where ai-os is.
  var origin = script.getAttribute("data-origin") || (script.src && new URL(script.src, location.href).origin);
  if (!origin) {
    console.error("ai-os embed: data-origin is missing");
    return;
  }
  var name = script.getAttribute("data-embed");
  if (!name) {
    console.error("ai-os embed: data-embed is missing");
    return;
  }

  var values = {};
  Array.prototype.forEach.call(script.attributes, function (attribute) {
    if (attribute.name.indexOf("data-ctx-") === 0) values[attribute.name.slice(9).replace(/-/g, "_")] = attribute.value;
  });
  var page = Object.assign({}, values);
  if (script.getAttribute("data-page") !== "off") {
    page.page_url = location.href;
    page.page_title = document.title;
  }

  function frameAddress() {
    var query = Object.keys(values)
      .map(function (key) {
        return "ctx_" + encodeURIComponent(key) + "=" + encodeURIComponent(values[key]);
      })
      .join("&");
    return origin + "/embed/" + encodeURIComponent(name) + (query ? "?" + query : "");
  }

  function makeFrame() {
    var frame = document.createElement("iframe");
    frame.src = frameAddress();
    frame.title = script.getAttribute("data-label") || "Chat";
    // The microphone only for the chat's own origin; it asks for it only where the
    // embedded chat allows voice, and the browser still asks the visitor.
    frame.setAttribute("allow", "clipboard-write; microphone " + origin);
    frame.style.cssText = "width:100%;height:100%;border:0;display:block;background:transparent";
    window.addEventListener("message", function (event) {
      if (event.source !== frame.contentWindow || event.origin !== origin) return;
      if (event.data && event.data.type === "aios-embed-ready") {
        frame.contentWindow.postMessage({ type: "aios-embed-context", page: page }, origin);
      }
    });
    return frame;
  }

  function inline(target) {
    var box = document.createElement("div");
    box.style.cssText = "width:100%;height:" + (script.getAttribute("data-height") || "640px");
    box.appendChild(makeFrame());
    target.appendChild(box);
  }

  // The button's look: the embedded chat's settings, unless an attribute says otherwise.
  function setting(attribute, value, fallback) {
    return script.getAttribute(attribute) || value || fallback;
  }

  function bubble(look) {
    var color = setting("data-color", look.button_color, "#4f46e5");
    var side = setting("data-position", look.button_position, "right") === "left" ? "left" : "right";
    var label = setting("data-label", look.button_label, "Chat");
    var width = (look.panel_width || 400) + "px";
    var height = (look.panel_height || 640) + "px";
    var chat = '<svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>';
    var close = '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M18 6 6 18M6 6l12 12"/></svg>';

    var button = document.createElement("button");
    button.type = "button";
    button.title = label;
    button.setAttribute("aria-label", label);
    button.setAttribute("aria-expanded", "false");
    button.innerHTML = chat;
    button.style.cssText =
      "position:fixed;bottom:20px;" + side + ":20px;z-index:2147483646;width:56px;height:56px;border-radius:50%;border:0;" +
      "background:" + color + ";color:#fff;cursor:pointer;display:flex;align-items:center;justify-content:center;" +
      "box-shadow:0 6px 20px rgba(0,0,0,.25)";

    var panel = document.createElement("div");
    panel.setAttribute("role", "dialog");
    panel.setAttribute("aria-label", label);
    panel.style.cssText =
      "position:fixed;bottom:88px;" + side + ":20px;z-index:2147483647;width:" + width + ";height:" + height + ";" +
      "max-width:calc(100vw - 40px);max-height:calc(100vh - 108px);border-radius:16px;overflow:hidden;" +
      "box-shadow:0 12px 40px rgba(0,0,0,.3);background:#fff;display:none";

    var open = false;
    button.addEventListener("click", function () {
      open = !open;
      // The frame is made on first opening, so a page that never opens the chat loads nothing of it.
      if (open && !panel.firstChild) panel.appendChild(makeFrame());
      panel.style.display = open ? "block" : "none";
      button.innerHTML = open ? close : chat;
      button.setAttribute("aria-expanded", String(open));
    });
    document.body.appendChild(panel);
    document.body.appendChild(button);
  }

  function start(look) {
    var selector = script.getAttribute("data-target");
    if (!selector) return bubble(look);
    var target = document.querySelector(selector);
    if (target) inline(target);
    else console.error("ai-os embed: no element matches " + selector);
  }

  // The embedded chat's look, read across origins (ai-os allows it for the chat's own
  // sites); without it, the defaults and the attributes.
  function begin() {
    fetch(origin + "/embed/" + encodeURIComponent(name) + "/info", { credentials: "omit" })
      .then(function (response) {
        return response.ok ? response.json() : {};
      })
      .then(
        function (info) {
          start(info.appearance || {});
        },
        function () {
          start({});
        }
      );
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", begin);
  else begin();
})();
