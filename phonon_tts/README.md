# Phonon TTS relay

Home Assistant add-on: a Wyoming TTS server that relays to Phonon (`phonon:40m-multilingual`) on an Ollama server
(`/v1/audio/speech`), with automatic fallback to Piper. Announces itself to Home Assistant through Wyoming discovery.

Options: `ollama` (Ollama URL), `model`, `voice`, `fallback` (Wyoming URI of a Piper server, e.g. `tcp://core-piper:10200`),
`keepwarm` (seconds between tiny keep-alive syntheses, 0 disables), `timeout` (seconds before falling back to Piper).
Host port 10210 maps to the add-on's Wyoming port 10200.
