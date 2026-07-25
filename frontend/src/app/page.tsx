import styles from "./page.module.css";
import { TranscriberWorkspace } from "@/components/transcriber/TranscriberWorkspace";

export default function Home() {
  return (
    <div className={styles.page}>
      <header className={styles.header}>
        <div>
          <p className={styles.eyebrow}>First-version interface</p>
          <h1>YouTube Clip Transcriber</h1>
          <p className={styles.subtitle}>
            Select part of a YouTube video and turn it into editable text.
          </p>
        </div>
        <p className={styles.notice}>
          The first transcription may take longer while the speech-recognition model loads.
        </p>
      </header>

      <main className={styles.main}>
        <TranscriberWorkspace />
      </main>
    </div>
  );
}
