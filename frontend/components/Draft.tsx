import { Notice } from "./ui";

/** Stays until the operator has replaced the text. A made-up contract would be worse than none. */
export default function Draft() {
  return (
    <Notice>
      This page is a draft by a developer, not by a lawyer. Whoever runs this site has to replace it before other people use the service.
    </Notice>
  );
}
