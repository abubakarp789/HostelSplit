import { useEffect } from "react";

const FOCUSABLE_SELECTOR = [
  "a[href]",
  "button:not(:disabled)",
  "input:not(:disabled)",
  "select:not(:disabled)",
  "textarea:not(:disabled)",
  "[tabindex]:not([tabindex='-1'])",
].join(", ");

/**
 * Trap Tab focus inside an open modal dialog, close on Escape, and restore prior focus on unmount.
 */
export default function useDialogA11y(dialogRef, onClose, disabled = false) {
  useEffect(() => {
    const previousFocus = document.activeElement;
    const panel = dialogRef.current;
    if (panel) {
      const focusables = panel.querySelectorAll(FOCUSABLE_SELECTOR);
      const target = focusables[0] || panel;
      if (typeof target.focus === "function") {
        target.focus();
      }
    }

    function handleKeyDown(event) {
      if (event.key === "Escape") {
        if (!disabled && typeof onClose === "function") {
          event.preventDefault();
          onClose();
        }
        return;
      }

      if (event.key !== "Tab" || !dialogRef.current) return;
      const focusables = Array.from(dialogRef.current.querySelectorAll(FOCUSABLE_SELECTOR));
      if (focusables.length === 0) return;

      const first = focusables[0];
      const last = focusables[focusables.length - 1];

      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first.focus();
      }
    }

    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      if (previousFocus && typeof previousFocus.focus === "function") {
        previousFocus.focus();
      }
    };
  }, [dialogRef, onClose, disabled]);
}
