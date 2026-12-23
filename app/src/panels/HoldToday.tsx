// "Hold to see today": the one way to compare with the district as it is. Hold the button (mouse,
// finger or space bar) and the new trees go; let go and they come back. A quick tap or click keeps
// today on until the next tap, because a long press is easy to miss on a touch screen.

import { useEffect, useRef, useState } from "react";
import { useResultStatus, useStore } from "../state/store";

/** Shorter than this counts as a tap, which keeps today on; longer is a hold. */
const TAP_MS = 280;

export function HoldToday() {
  const peek = useStore((s) => s.peekToday);
  const setPeek = useStore.getState().setPeekToday;
  const status = useResultStatus();
  // with the model for today's trees on, a setting differs from today even with no new tree
  const anyNew = status.kind === "ready" && (status.results.summary.trees.new > 0 || !!status.results.summary.baseline);
  const [sticky, setSticky] = useState(false);
  const down = useRef<{ at: number; wasSticky: boolean } | null>(null);

  // nothing to compare: nothing switched on, or no sites of this kind here
  useEffect(() => {
    if (!anyNew && status.kind === "ready") {
      setSticky(false);
      setPeek(false);
    }
  }, [anyNew, status.kind, setPeek]);

  // let go anywhere: a pointer released off the button still ends the hold
  useEffect(() => {
    const up = () => release();
    window.addEventListener("pointerup", up);
    window.addEventListener("pointercancel", up);
    window.addEventListener("blur", up);
    return () => {
      window.removeEventListener("pointerup", up);
      window.removeEventListener("pointercancel", up);
      window.removeEventListener("blur", up);
    };
  });

  function press() {
    if (down.current) return;
    down.current = { at: performance.now(), wasSticky: sticky };
    if (sticky) return; // a tap while kept on turns it off, on release
    setPeek(true);
  }

  function release() {
    const d = down.current;
    if (!d) return;
    down.current = null;
    if (d.wasSticky) {
      setSticky(false);
      setPeek(false);
      return;
    }
    if (performance.now() - d.at < TAP_MS) setSticky(true);
    else setPeek(false);
  }

  const label = !peek ? "Hold to see today" : sticky ? "Showing today · tap to go back" : "Showing today";
  return (
    <button
      type="button"
      className={`hold${peek ? " on" : ""}`}
      aria-pressed={peek}
      disabled={!anyNew}
      title={anyNew ? "Hold to see the district as it is today. A quick tap keeps it on." : "Nothing is planted in this setting."}
      onPointerDown={(e) => {
        if (e.button !== 0) return;
        e.preventDefault(); // no text selection or long-press menu on a phone
        press();
      }}
      onContextMenu={(e) => e.preventDefault()}
      onKeyDown={(e) => {
        if (e.key === " " || e.key === "Enter") {
          e.preventDefault();
          if (!e.repeat) press();
        }
      }}
      onKeyUp={(e) => {
        if (e.key === " " || e.key === "Enter") release();
      }}
    >
      <svg viewBox="0 0 24 24" aria-hidden="true">
        <path d="M9 11V5.5a1.5 1.5 0 0 1 3 0V11m0-1.5a1.5 1.5 0 0 1 3 0V11m0-.5a1.5 1.5 0 0 1 3 0v4.5a6 6 0 0 1-6 6h-1a6 6 0 0 1-4.9-2.5L4.6 15a1.5 1.5 0 0 1 2.4-1.8L9 15.5" />
      </svg>
      {label}
    </button>
  );
}

/** A tag across the top of the map while today is showing, so it is clear what changed and why. */
export function TodayTag() {
  const peek = useStore((s) => s.peekToday);
  if (!peek) return null;
  return (
    <div className="todaytag" role="status">
      The district today, before any new trees
    </div>
  );
}
