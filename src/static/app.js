"use strict";

// Longer than the Lambda's own 10 second limit, so its answer arrives first.
const REQUEST_TIMEOUT_MS = 15000;

const GRADE_TONES = { A: "good", B: "good", C: "warn", D: "warn", F: "bad" };

// What each header is for, and a starting value to suggest when it fails.
const HEADER_HELP = {
  "Strict-Transport-Security": {
    purpose: "Tells browsers to always use HTTPS for this site.",
    example: "Strict-Transport-Security: max-age=31536000",
  },
  "Content-Security-Policy": {
    purpose: "Limits where scripts and other content can load from.",
    example: "Content-Security-Policy: default-src 'self'",
    caution: "Test this one first. A strict policy can block content the site needs.",
  },
  "X-Content-Type-Options": {
    purpose: "Stops browsers guessing a file's type.",
    example: "X-Content-Type-Options: nosniff",
  },
  "X-Frame-Options": {
    purpose: "Stops other sites showing this one inside a frame.",
    example: "X-Frame-Options: DENY",
  },
  "Referrer-Policy": {
    purpose: "Controls how much of the address is shared with other sites.",
    example: "Referrer-Policy: strict-origin-when-cross-origin",
  },
  "Permissions-Policy": {
    purpose: "Turns off browser features the site does not use.",
    example: "Permissions-Policy: camera=(), microphone=(), geolocation=()",
  },
};

const byId = (id) => document.getElementById(id);

const form = byId("scan-form");
const input = byId("url");
const button = byId("scan-button");
const message = byId("message");
const results = byId("results");

/** Create an element. Text is always set as text, never parsed as HTML. */
function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text) node.textContent = text;
  return node;
}

/** Let people type "example.com". Anything with a scheme is left for the API to judge. */
function withScheme(text) {
  return /^[a-z][a-z0-9+.-]*:\/\//i.test(text) ? text : `https://${text}`;
}

function setBusy(busy) {
  button.disabled = busy;
  byId("button-text").textContent = busy ? "Scanning" : "Scan";
}

function showError(text) {
  message.textContent = text;
  message.hidden = false;
}

function errorText(status, body) {
  // API Gateway sends these itself, before the request reaches the scanner.
  if (status === 429 || status === 503) {
    return "Too many scans at once. Wait a few seconds and try again.";
  }
  if (status === 502 && body?.error) {
    return `${body.error}. Check the address, or try again if the site is slow.`;
  }
  return body?.error ?? "The scan failed. Try again in a moment.";
}

async function requestScan(url) {
  let response;

  try {
    response = await fetch("/scan", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url }),
      signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
    });
  } catch (error) {
    throw new Error(
      error.name === "TimeoutError"
        ? "The scan took too long. Try again."
        : "Could not reach the scanner. Check your connection and try again.",
    );
  }

  const body = await response.json().catch(() => null);
  if (!response.ok || !body) throw new Error(errorText(response.status, body));
  return body;
}

function renderCheck(check) {
  const help = HEADER_HELP[check.header];
  const item = element("li", "check");
  const details = element("div");

  details.append(element("h3", "", check.header));
  if (help) details.append(element("p", "", help.purpose));
  details.append(element("p", "muted small", check.detail));

  if (!check.passed && help) {
    const fix = element("div", "fix small");
    fix.append(element("span", "", "Example that passes:"));
    fix.append(element("code", "", help.example));
    if (help.caution) fix.append(element("p", "muted", help.caution));
    details.append(fix);
  }

  item.append(
    element("span", `status ${check.passed ? "good" : "bad"}`, check.passed ? "Pass" : "Fail"),
    details,
  );
  return item;
}

function renderResults(scan) {
  const passed = scan.checks.filter((check) => check.passed).length;
  const isRedirect = scan.status_code >= 300 && scan.status_code < 400;

  const grade = byId("grade");
  grade.textContent = scan.grade;
  grade.className = `grade ${GRADE_TONES[scan.grade] ?? "bad"}`;
  // The heading below says the grade in words, so it is not read out twice.
  grade.setAttribute("aria-hidden", "true");

  byId("results-heading").textContent =
    `Grade ${scan.grade}: ${passed} of ${scan.checks.length} checks passed`;
  byId("scanned-url").textContent = scan.url;
  byId("scan-meta").textContent =
    `Score ${scan.score} out of 100. The site answered with HTTP ${scan.status_code}. ` +
    `Scanned ${new Date(scan.scanned_at).toLocaleString()}.`;

  const note = byId("redirect-note");
  note.hidden = !isRedirect;
  note.textContent = isRedirect
    ? "This address redirects somewhere else, and the grade is for the redirect itself. " +
      "Scan the address it leads to for the real page, for example with https:// or www."
    : "";

  // Failures first, since those are what needs doing. The sort is stable.
  const ordered = [...scan.checks].sort((a, b) => Number(a.passed) - Number(b.passed));
  byId("checks").replaceChildren(...ordered.map(renderCheck));

  results.hidden = false;
  results.focus();
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (button.disabled) return;

  // Clear the last scan so an old grade never sits under a new address.
  message.hidden = true;
  results.hidden = true;

  const typed = input.value.trim();
  if (!typed) {
    showError("Enter a website address to scan.");
    input.focus();
    return;
  }

  const url = withScheme(typed);
  input.value = url;
  setBusy(true);

  try {
    renderResults(await requestScan(url));
  } catch (error) {
    showError(error.message);
  } finally {
    setBusy(false);
  }
});
