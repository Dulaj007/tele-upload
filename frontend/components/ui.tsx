import { cloneElement, useId, type ReactElement, type ReactNode } from "react";

type Control = ReactElement<{ id?: string; "aria-describedby"?: string }>;

/** A label with its control. The hint is read out together with it. */
export function Field({ label, hint, children }: { label: string; hint?: ReactNode; children: Control }) {
  const id = useId();
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      {cloneElement(children, { id, "aria-describedby": hint ? `${id}-hint` : undefined })}
      {hint && <small id={`${id}-hint`}>{hint}</small>}
    </div>
  );
}

export function Notice({ kind, children }: { kind?: "good" | "bad"; children: ReactNode }) {
  return (
    <div className={`notice ${kind ?? ""}`} role={kind === "bad" ? "alert" : "status"}>
      {children}
    </div>
  );
}
