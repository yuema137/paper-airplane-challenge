/* Single configuration file for the Paper Airplane Challenge online simulator.
 * Leave apiBase empty for same-origin hosting, or set it to the Hugging Face Space URL
 * when deployed on GitHub Pages (for example: 'https://your-org-paper-airplane-play.hf.space').
 *
 * The three default throws are bundled under defaultsDir so pressing Fly with default
 * settings replays instantly even when the backend is asleep or unavailable.
 */
window.PLAY_CONFIG = Object.assign(
  {
    apiBase: '',
    defaultsDir: 'play-defaults',
  },
  window.PLAY_CONFIG || {}
);
