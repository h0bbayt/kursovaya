const timer = document.querySelector("[data-seconds]");
if (timer) {
  const display = timer.querySelector("[role=timer]");
  const deadline = Date.now() + Number(timer.dataset.seconds) * 1000;
  const update = () => {
    const seconds = Math.max(0, Math.ceil((deadline - Date.now()) / 1000));
    const minutes = String(Math.floor(seconds / 60)).padStart(2, "0");
    display.textContent = minutes + ":" + String(seconds % 60).padStart(2, "0");
    timer.classList.toggle("ending", seconds <= 60);
    if (seconds === 0) {
      window.location.replace(window.location.pathname);
    } else {
      window.setTimeout(update, 250);
    }
  };
  update();
}
