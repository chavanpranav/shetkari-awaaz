// Single persistent Audio element unlocked on the user's mic click
// so async voice responses can auto-play reliably across browsers.
const SILENT_WAV =
  "data:audio/wav;base64,UklGRigAAABXQVZFZm10IBIAAAABAAEARKwAAIhYAQACABAAAABkYXRhAgAAAAEA";

let sharedAudio = null;
let unlocked = false;

export function getSharedAudio() {
  if (!sharedAudio) {
    sharedAudio = new Audio();
    sharedAudio.preload = "auto";
  }
  return sharedAudio;
}

export function unlockAudioPlayback() {
  const audio = getSharedAudio();
  if (unlocked) return;

  try {
    audio.muted = true;
    audio.src = SILENT_WAV;
    const playPromise = audio.play();
    if (playPromise && typeof playPromise.then === "function") {
      playPromise
        .then(() => {
          audio.pause();
          audio.currentTime = 0;
          audio.muted = false;
          unlocked = true;
        })
        .catch(() => {
          audio.muted = false;
        });
    } else {
      audio.muted = false;
      unlocked = true;
    }
  } catch {
    audio.muted = false;
  }
}
