import React, { useEffect, useRef, useState } from "react";
import { useLocation } from "react-router-dom";

/** The 3D scene is decoration: it loads after the page and the app works the same without it. */
export default function Backdrop() {
  const canvas = useRef(null);
  const scene = useRef(null);
  const [ready, setReady] = useState(false);
  const { pathname } = useLocation();
  const path = useRef(pathname);
  path.current = pathname;

  useEffect(() => {
    let cancelled = false;
    import("../scene/resumeScene")
      .then(({ createResumeScene }) => {
        if (cancelled) return;
        scene.current = createResumeScene(canvas.current);
        scene.current.setRoute(path.current);
        setReady(true);
      })
      .catch(() => {
        // No WebGL: the gradient background stays.
      });
    return () => {
      cancelled = true;
      scene.current?.dispose();
      scene.current = null;
    };
  }, []);

  useEffect(() => scene.current?.setRoute(pathname), [pathname]);

  // Panels catch a little light where the cursor is.
  useEffect(() => {
    const onMove = (event) => {
      const card = event.target.closest?.(".card, .kanban-column, .sample-resume, .backlog-list");
      if (!card) return;
      const box = card.getBoundingClientRect();
      card.style.setProperty("--mx", `${event.clientX - box.left}px`);
      card.style.setProperty("--my", `${event.clientY - box.top}px`);
    };
    window.addEventListener("pointermove", onMove, { passive: true });
    return () => window.removeEventListener("pointermove", onMove);
  }, []);

  return (
    <canvas
      ref={canvas}
      aria-hidden="true"
      className={`backdrop${ready ? " is-ready" : ""}${pathname === "/" ? " is-hero" : ""}`}
    />
  );
}
