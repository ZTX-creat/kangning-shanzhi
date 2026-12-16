let speechId = 0

export function speechSupported(): boolean {
  return typeof window !== 'undefined' && 'speechSynthesis' in window
    && 'SpeechSynthesisUtterance' in window
}

export function stopSpeech(): void {
  speechId += 1
  if (speechSupported()) window.speechSynthesis.cancel()
}

export function speak(
  text: string,
  options: { rate?: number; onEnd?: () => void; onError?: (message: string) => void } = {},
): boolean {
  if (!speechSupported()) {
    options.onError?.('当前浏览器不支持语音朗读')
    return false
  }
  stopSpeech()
  const id = speechId
  const utterance = new SpeechSynthesisUtterance(text)
  utterance.lang = 'zh-CN'
  utterance.rate = options.rate ?? (Number(localStorage.getItem('senior-speed')) || 0.9)
  utterance.pitch = 1
  utterance.onend = () => { if (speechId === id) options.onEnd?.() }
  utterance.onerror = () => {
    if (speechId === id) options.onError?.('无法朗读，请检查设备中文语音设置')
  }
  window.speechSynthesis.speak(utterance)
  return true
}

interface Recognition {
  lang: string
  continuous: boolean
  interimResults: boolean
  start: () => void
  abort: () => void
  onresult: (event: { results: ({ transcript: string }[] & {isFinal:boolean})[] }) => void
  onerror: (event: { error: string }) => void
  onend: () => void
}

type VoiceWindow = Window & {
  SpeechRecognition?: new () => Recognition
  webkitSpeechRecognition?: new () => Recognition
}

export function voiceInput(
  onText: (text: string) => void,
  onError: (message: string) => void,
  onEnd: () => void,
  onPreview?: (text:string)=>void,
): (() => void) | undefined {
  if (typeof window === 'undefined') return undefined
  const win = window as VoiceWindow
  const Speech = win.SpeechRecognition ?? win.webkitSpeechRecognition
  if (!Speech) {
    onError('此浏览器暂不支持语音搜索，请输入文字')
    return undefined
  }
  try {
    const recognition = new Speech()
    recognition.lang = 'zh-CN'
    recognition.continuous = false
    recognition.interimResults = !!onPreview
    recognition.onresult = event => {
      const text = event.results?.[0]?.[0]?.transcript?.trim()
      if (text && onPreview && !event.results[0].isFinal) onPreview(text)
      else if(text) onText(text)
    }
    recognition.onerror = event => {
      if (event.error === 'aborted') return
      onError(event.error === 'not-allowed'
        ? '麦克风未授权，请输入文字或检查浏览器设置'
        : '未识别到语音，请重试或输入文字')
    }
    recognition.onend = onEnd
    recognition.start()
    return () => recognition.abort()
  } catch {
    onError('无法启动语音搜索，请输入文字')
    return undefined
  }
}

export function watchSpeaking(onChange: (speaking: boolean) => void): () => void {
  if (!speechSupported()) return () => undefined
  let active = false
  const timer = window.setInterval(() => {
    const next = window.speechSynthesis.speaking
    if (next !== active) {
      active = next
      onChange(active)
    }
  }, 250)
  return () => {
    window.clearInterval(timer)
  }
}
