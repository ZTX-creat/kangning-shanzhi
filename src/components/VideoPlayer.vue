<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import {
  Bone, Droplets, Drumstick, Fish, FlaskConical, HeartPulse, Leaf, Pause, Play, SkipBack,
  SkipForward, Soup, Sparkles, Sun, Utensils, Volume2, VolumeX, Wheat, X, Mic,
} from 'lucide-vue-next'
import type { VideoData } from '../types'
import { speak, stopSpeech, voiceInput } from '../lib/speech'

const props = defineProps<{ video: VideoData }>()
const emit = defineEmits<{ close: []; complete: []; next: [] }>()
const native=ref<HTMLVideoElement>(),hearing=ref(false),feedback=ref('')
let abort:(()=>void)|undefined
function listen(){
  if(hearing.value){abort?.();hearing.value=false;return}
  const media=native.value
  if(media)media.pause()
  else pause()
  hearing.value=true
  feedback.value=''
  abort=voiceInput(raw=>{
    const t=raw.replace(/[，。？！\s]/g,'')
    hearing.value=false
    if(/^(关闭|退出)(视频)?$/.test(t))return emit('close')
    if(/^(下一个|换一个)(视频)?$/.test(t))return emit('next')
    if(t==='暂停')return
    if(/^(重播|从头播放|重新播放)$/.test(t)){
      if(media)media.currentTime=0
      else index.value=elapsed.value=0
    }else if(media&&/声音|音量/.test(t)&&/大|小/.test(t)){
      media.volume=Math.max(0,Math.min(1,media.volume+(/大/.test(t)?.15:-.15)))
      media.muted=false
    }else if(!/^(继续|播放|继续播放)$/.test(t)){feedback.value='没有听清，请再说一次。';return}
    if(media)media.play().catch(()=>feedback.value='请点播放继续。')
    else play()
  },m=>{feedback.value=m;hearing.value=false},()=>{hearing.value=false})
}

const index = ref(0)
const elapsed = ref(0)
const playing = ref(true)
const voice = ref(false)
let timer: number | undefined

const slide = computed(() => props.video.slides[index.value])
const slideCount = computed(() => props.video.slides.length)
const totalElapsed = computed(() =>
  props.video.slides.slice(0, index.value).reduce((sum, item) => sum + item.duration, 0) + elapsed.value)
const progress = computed(() => Math.min(100, (totalElapsed.value / Math.max(1, props.video.duration)) * 100))
const timeLabel = computed(() => {
  const current = Math.round(totalElapsed.value)
  return `${Math.floor(current / 60)}:${String(current % 60).padStart(2, '0')} / ${Math.floor(props.video.duration / 60)}:${String(props.video.duration % 60).padStart(2, '0')}`
})
const artIcon = computed(() => ({
  fish: Fish, greens: Leaf, bowl: Soup, salt: FlaskConical, protein: Drumstick, spoon: Utensils,
  rice: Wheat, sun: Sun, heart: HeartPulse, water: Droplets, fishbone: Bone,
}[slide.value?.art || ''] || Sparkles))
const toneClass = computed(() => props.video.tone || 'green')

function narrate() {
  if (!voice.value || !slide.value) return
  speak(slide.value.caption, { rate: props.video.speech_rate || 0.85 })
}

function stopTimer() {
  if (timer !== undefined) {
    window.clearInterval(timer)
    timer = undefined
  }
}

function startTimer() {
  stopTimer()
  timer = window.setInterval(() => {
    const duration = slide.value?.duration || 1
    elapsed.value += 0.1
    if (elapsed.value >= duration) {
      if (index.value >= slideCount.value - 1) {
        finish()
      } else {
        index.value += 1
        elapsed.value = 0
        narrate()
      }
    }
  }, 100)
}

function play() {
  if (playing.value) return
  if (index.value >= slideCount.value) {
    index.value = 0
    elapsed.value = 0
  }
  playing.value = true
  startTimer()
  narrate()
}

function pause() {
  playing.value = false
  stopTimer()
  stopSpeech()
}

function toggle() {
  playing.value ? pause() : play()
}

function go(direction: number) {
  const next = index.value + direction
  if (next < 0) return
  if (next >= slideCount.value) {
    finish()
    return
  }
  stopSpeech()
  index.value = next
  elapsed.value = 0
  if (playing.value) narrate()
}

function toggleVoice() {
  voice.value = !voice.value
  if (voice.value) narrate()
  else stopSpeech()
}

function finish() {
  stopTimer()
  playing.value = false
  stopSpeech()
  emit('complete')
  window.setTimeout(() => emit('close'), 280)
}

function onKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape') emit('close')
  if (event.key === ' ') {
    event.preventDefault()
    toggle()
  }
}

onMounted(() => {
  window.addEventListener('keydown', onKeydown)
  if (!props.video.url) startTimer()
})
onBeforeUnmount(() => {
  abort?.()
  stopTimer()
  stopSpeech()
  window.removeEventListener('keydown', onKeydown)
})
</script>

<template>
  <Teleport to="body">
    <div class="video-backdrop" role="dialog" aria-modal="true" :aria-label="video.title">
      <div class="video-shell" :class="toneClass">
        <header class="video-head">
          <div>
            <span class="video-kicker">饮食小课堂 · {{ video.source_type === 'national' ? '权威存量' : '院内实拍' }}</span>
            <h2>{{ video.title }}</h2>
            <p>{{ video.presenter }} · {{ video.source }}</p>
          </div>
          <button class="icon-btn" aria-label="关闭小课堂" @click="emit('close')"><X :size="21" /></button>
        </header>

        <button class="videoMic" @click="listen"><Mic/>{{hearing?'正在听 · 停止':'语音控制'}}</button>
        <p v-if="feedback" role="status">{{feedback}}</p>
        <div v-if="video.url" class="video-native">
          <video ref="native" :src="video.url" controls autoplay @ended="finish">
            <track v-if="video.captions" kind="captions" label="中文" default />
          </video>
        </div>
        <div v-else class="video-stage">
          <div class="video-orbit one"></div>
          <div class="video-orbit two"></div>
          <Transition name="slide-fade" mode="out-in">
            <div :key="index" class="video-scene">
              <component :is="artIcon" :size="92" :stroke-width="1.15" />
              <span class="scene-tag">{{ slide?.art }}</span>
            </div>
          </Transition>
          <div class="video-caption" aria-live="polite">
            <p>{{ slide?.caption }}</p>
          </div>
        </div>

        <div class="video-progress" aria-hidden="true"><i :style="{ width: progress + '%' }"></i></div>
        <footer class="video-foot">
          <div class="video-controls">
            <button class="icon-btn" aria-label="上一段" @click="go(-1)"><SkipBack :size="19" /></button>
            <button class="video-play" :aria-label="playing ? '暂停' : '播放'" @click="toggle">
              <Pause v-if="playing" :size="22" /><Play v-else :size="22" />
            </button>
            <button class="icon-btn" aria-label="下一段" @click="go(1)"><SkipForward :size="19" /></button>
            <button class="icon-btn" :class="{ active: voice }" :aria-label="voice ? '关闭朗读' : '开启朗读'"
              :aria-pressed="voice" @click="toggleVoice">
              <Volume2 v-if="voice" :size="19" /><VolumeX v-else :size="19" />
            </button>
          </div>
          <div class="video-meta">
            <span>{{ timeLabel }}</span>
            <span class="video-dots">
              <i v-for="(_, i) in video.slides" :key="i" :class="{ active: i === index }"></i>
            </span>
            <span>字幕已放大</span>
          </div>
        </footer>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.videoMic{display:flex;align-items:center;justify-content:center;gap:8px;width:100%;min-height:52px;font-size:20px;color:#13543c;background:#e5f5ed;border:none}
.video-backdrop {
  position: fixed; inset: 0; z-index: 95; background: rgba(18, 26, 21, .72);
  backdrop-filter: blur(8px); display: grid; place-items: center; padding: 18px;
}
.video-shell {
  width: min(860px, 100%); max-height: 92vh; display: flex; flex-direction: column;
  background: #fbf7ec; border-radius: 24px; overflow: hidden; box-shadow: 0 30px 90px rgba(0,0,0,.35);
  border: 1px solid rgba(255,255,255,.35);
}
.video-head { display: flex; justify-content: space-between; gap: 16px; align-items: flex-start; padding: 18px 22px 14px; }
.video-head h2 { font-family: var(--font-display); font-size: clamp(20px, 2.6vw, 28px); letter-spacing: .02em; }
.video-head p { color: var(--muted); font-size: 12px; margin-top: 4px; }
.video-kicker { font-size: 11px; letter-spacing: .12em; color: var(--green); font-weight: 700; }
.video-stage {
  position: relative; aspect-ratio: 16 / 9; margin: 0 22px; border-radius: 18px; overflow: hidden;
  background: linear-gradient(135deg, #e8efe2, #d7e3d3 60%, #f3e4c9);
  display: grid; place-items: center; isolation: isolate;
}
.video-shell.amber .video-stage { background: linear-gradient(135deg, #f7ecd6, #efd9b2 60%, #e7e2c9); }
.video-shell.blue .video-stage { background: linear-gradient(135deg, #e4eef4, #cfe0e9 60%, #e7e8dc); }
.video-shell.coral .video-stage { background: linear-gradient(135deg, #f6e6df, #efd4c9 60%, #eadfd0); }
.video-scene { position: relative; z-index: 2; display: grid; place-items: center; color: var(--green-deep); gap: 10px; }
.video-shell.amber .video-scene { color: #7b4e0d; }
.video-shell.blue .video-scene { color: #28536b; }
.video-shell.coral .video-scene { color: #8c352c; }
.scene-tag { font-size: 11px; letter-spacing: .18em; text-transform: uppercase; opacity: .45; }
.video-orbit { position: absolute; border-radius: 50%; border: 1px solid rgba(47, 107, 79, .15); }
.video-orbit.one { width: 340px; height: 340px; right: -80px; top: -120px; }
.video-orbit.two { width: 220px; height: 220px; left: -50px; bottom: -70px; border-style: dashed; }
.video-caption {
  position: absolute; left: 0; right: 0; bottom: 0; z-index: 3;
  background: linear-gradient(transparent, rgba(23, 33, 26, .78));
  color: #fffaf0; padding: 44px 24px 18px;
}
.video-caption p { font-size: clamp(18px, 2.5vw, 24px); line-height: 1.5; font-weight: 650; max-width: 760px; text-wrap: balance; }
.video-progress { height: 4px; background: #e3ddcf; margin: 14px 22px 0; border-radius: 99px; overflow: hidden; }
.video-progress i { display: block; height: 100%; background: var(--green); border-radius: inherit; transition: width .1s linear; }
.video-foot { display: flex; justify-content: space-between; gap: 12px; align-items: center; padding: 13px 22px 18px; flex-wrap: wrap; }
.video-controls { display: flex; align-items: center; gap: 6px; }
.video-play { width: 44px; height: 44px; border-radius: 50%; border: 0; background: var(--green); color: #fff; display: grid; place-items: center; box-shadow: 0 8px 20px rgba(47,107,79,.24); }
.video-play:hover { background: var(--green-deep); }
.icon-btn.active { color: var(--green); background: var(--green-soft); }
.video-meta { display: flex; align-items: center; gap: 12px; color: var(--muted); font-size: 12px; }
.video-dots { display: inline-flex; gap: 4px; }
.video-dots i { width: 6px; height: 6px; border-radius: 50%; background: #d6d0c2; }
.video-dots i.active { background: var(--green); width: 16px; border-radius: 99px; }
.video-native { margin: 0 22px; border-radius: 18px; overflow: hidden; background: #000; }
.video-native video { width: 100%; max-height: 55vh; }
.slide-fade-enter-active, .slide-fade-leave-active { transition: opacity .32s ease, transform .32s ease; }
.slide-fade-enter-from { opacity: 0; transform: translateY(10px) scale(.98); }
.slide-fade-leave-to { opacity: 0; transform: translateY(-8px) scale(1.01); }
@media (max-width: 640px) {
  .video-head, .video-foot { padding-left: 14px; padding-right: 14px; }
  .video-stage { margin: 0 14px; aspect-ratio: 4 / 3; }
  .video-caption { padding: 34px 14px 12px; }
  .video-caption p { font-size: 17px; }
  .video-progress { margin-left: 14px; margin-right: 14px; }
  .video-meta { display: none; }
}
</style>
