"use strict";

const replay = document.querySelector("#replay");
const start = document.querySelector("#start");
const toggle = document.querySelector("#toggle");
const seek = document.querySelector("#seek");
const clock = document.querySelector("#clock");
const playback = document.querySelector("#playback");
const first = Date.parse("2026-07-13T17:50:00Z");
const lead = 0.8;
const replaySeconds = 23;
const compression = 300;
const localTime = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/New_York",
  hour: "numeric",
  minute: "2-digit",
  second: "2-digit",
  timeZoneName: "short",
});

function update() {
  const at = replay.currentTime;
  seek.value = at;
  const historicalSeconds = Math.floor(Math.max(0, Math.min(replaySeconds, at - lead)) * compression);
  const local = localTime.format(new Date(first + historicalSeconds * 1000));
  const hour = 13 + Math.floor((50 * 60 + historicalSeconds) / 3600);
  const minute = Math.floor((50 * 60 + historicalSeconds) / 60) % 60;
  const second = historicalSeconds % 60;
  const pad = (n) => String(n).padStart(2, "0");
  clock.textContent = local;
  clock.dateTime = `2026-07-13T${pad(hour)}:${pad(minute)}:${pad(second)}-04:00`;
  seek.setAttribute("aria-valuetext", local);
  toggle.textContent = replay.ended ? "Replay" : replay.paused ? "Play replay" : "Pause";
  start.hidden = !replay.paused || at > 0;
}

async function play() {
  try {
    if (replay.ended) replay.currentTime = 0;
    await replay.play();
  } catch {
    replay.controls = true;
    delete replay.dataset.custom;
    start.hidden = true;
    playback.hidden = true;
  }
}

start.addEventListener("click", play);
toggle.addEventListener("click", () => {
  if (replay.paused) play();
  else replay.pause();
});
seek.addEventListener("input", () => {
  replay.currentTime = Number(seek.value);
  update();
});
for (const event of ["timeupdate", "seeked", "play", "pause", "ended"]) {
  replay.addEventListener(event, update);
}
replay.addEventListener("loadedmetadata", () => { seek.max = replay.duration; });
replay.controls = false;
replay.dataset.custom = "";
playback.hidden = false;
update();
