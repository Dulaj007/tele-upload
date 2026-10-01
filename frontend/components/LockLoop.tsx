"use client";

import { useEffect, useRef, useState } from "react";
import Lock from "./Lock";

const CARGO = ["ZIP", "MP4", "PDF", "PSD", "FLAC", "GPX"];
const FILL = 3.6;

type Scene = { trip: number; at: number; filling: boolean; ready: boolean };

/** What happens next, and how long the picture stays before that. */
function next(scene: Scene, steps: number): [Scene, number] {
  const { trip, at, filling } = scene;
  if (at > steps + 1) return [{ trip: trip + 1, at: 0, filling: false, ready: false }, 2.6];
  if (at === 0) return [{ ...scene, at: 1 }, 1.2];
  if (!filling) return [{ ...scene, filling: true }, 2.8];
  if (!scene.ready) return [{ ...scene, ready: true }, FILL];
  return [{ trip, at: at < steps ? at + 1 : steps + 2, filling: false, ready: false }, 0.8];
}

/** The lock on the home page: boat after boat, as long as somebody can see it. */
export default function LockLoop({ steps }: { steps: number }) {
  const [scene, setScene] = useState<Scene>({ trip: 0, at: 1, filling: false, ready: false });
  const [playing, setPlaying] = useState(false);
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const watcher = new IntersectionObserver(([entry]) => setPlaying(Boolean(entry?.isIntersecting)));
    watcher.observe(box.current!);
    return () => watcher.disconnect();
  }, []);

  useEffect(() => {
    if (!playing) return;
    const [scene2, wait] = next(scene, steps);
    const timer = setTimeout(() => setScene(scene2), wait * 1000);
    return () => clearTimeout(timer);
  }, [scene, playing, steps]);

  return (
    <div ref={box}>
      <Lock steps={steps} at={scene.at} filling={scene.filling} ready={scene.ready} seconds={FILL} trip={scene.trip + 1} still={scene.trip === 0 && scene.at === 1 && !scene.filling} cargo={CARGO[scene.trip % CARGO.length]} />
    </div>
  );
}
