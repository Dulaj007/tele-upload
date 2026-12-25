"use client";

import Frame from "@/components/Frame";

export default function Problem({ retry }: { error: unknown; retry: () => void }) {
  return (
    <Frame>
      <div className="wrap page narrow">
        <h1>The lock is stuck</h1>
        <p>The server did not answer as it should. Wait a moment and try again.</p>
        <div>
          <button type="button" className="beam" onClick={() => retry()}>
            Try again
          </button>
        </div>
      </div>
    </Frame>
  );
}
