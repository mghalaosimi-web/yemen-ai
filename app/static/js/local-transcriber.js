// Local, in-browser speech-to-text. Audio is decoded and processed on the user's device.
const MODEL_ID = 'onnx-community/whisper-tiny';
const TRANSFORMERS_MODULE = 'https://cdn.jsdelivr.net/npm/@huggingface/transformers@3.8.1';
const TARGET_SAMPLE_RATE = 16000;
let pipelinePromise = null;

async function getTranscriber() {
  if (!pipelinePromise) {
    pipelinePromise = (async () => {
      const { pipeline, env } = await import(TRANSFORMERS_MODULE);
      env.allowRemoteModels = true;
      env.allowLocalModels = false;
      if (env.backends?.onnx?.wasm) env.backends.onnx.wasm.numThreads = 1;
      return pipeline('automatic-speech-recognition', MODEL_ID, {
        device: 'wasm',
        dtype: 'q8',
      });
    })().catch((error) => {
      pipelinePromise = null;
      throw error;
    });
  }
  return pipelinePromise;
}

function toMono16k(audioBuffer) {
  const channels = [];
  for (let index = 0; index < audioBuffer.numberOfChannels; index += 1) {
    channels.push(audioBuffer.getChannelData(index));
  }
  const sourceLength = audioBuffer.length;
  const mono = new Float32Array(sourceLength);
  for (const channel of channels) {
    for (let index = 0; index < sourceLength; index += 1) mono[index] += channel[index] / channels.length;
  }
  if (audioBuffer.sampleRate === TARGET_SAMPLE_RATE) return mono;

  const ratio = audioBuffer.sampleRate / TARGET_SAMPLE_RATE;
  const outputLength = Math.max(1, Math.floor(sourceLength / ratio));
  const output = new Float32Array(outputLength);
  for (let index = 0; index < outputLength; index += 1) {
    const position = index * ratio;
    const left = Math.floor(position);
    const right = Math.min(left + 1, sourceLength - 1);
    const fraction = position - left;
    output[index] = mono[left] * (1 - fraction) + mono[right] * fraction;
  }
  return output;
}

export async function transcribeAudioBlob(blob, locale = 'ar-SA') {
  if (!(blob instanceof Blob) || blob.size === 0) {
    throw new Error('ملف الصوت فارغ.');
  }
  const AudioContextClass = window.AudioContext || window.webkitAudioContext;
  if (!AudioContextClass) throw new Error('هذا المتصفح لا يدعم معالجة الصوت محلياً.');
  const context = new AudioContextClass();
  try {
    const buffer = await context.decodeAudioData(await blob.arrayBuffer());
    if (!buffer.length || !buffer.duration) throw new Error('تعذر قراءة محتوى الملف الصوتي.');
    const samples = toMono16k(buffer);
    const transcriber = await getTranscriber();
    const language = String(locale).toLowerCase().startsWith('en') ? 'english' : 'arabic';
    const result = await transcriber(samples, {
      language,
      task: 'transcribe',
      chunk_length_s: 30,
      stride_length_s: 5,
    });
    return String(result?.text || '').trim();
  } finally {
    await context.close().catch(() => {});
  }
}
