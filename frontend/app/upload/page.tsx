import type { Metadata } from "next";
import Frame from "@/components/Frame";
import UploadBot from "./UploadBot";

export const metadata: Metadata = { title: "Upload" };

export default function UploadPage() {
  return (
    <Frame>
      <div className="wrap page text">
        <h1>Upload in Telegram</h1>
        <p>There is no upload field here on purpose. Telegram moves the file, so it is not limited by a server of ours.</p>
        <ol className="stages">
          <li>
            <h3>Open the bot</h3>
            <p>
              Press <b>Upload files</b>. The window for uploads stays open for some minutes.
            </p>
          </li>
          <li>
            <h3>Send files</h3>
            <p>One or many, up to 2 GB each. Pictures keep their full quality when you send them as a file.</p>
          </li>
          <li>
            <h3>Copy the link</h3>
            <p>The bot answers every file with its own link. All of them are also under your files.</p>
          </li>
        </ol>
        <UploadBot />
      </div>
    </Frame>
  );
}
