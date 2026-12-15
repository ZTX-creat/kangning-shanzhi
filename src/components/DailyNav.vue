<script setup lang="ts">
import { House, CalendarDays, BookOpen, UsersRound, CircleUserRound } from 'lucide-vue-next'
defineProps<{active?:string}>()
defineEmits<{navigate:[name:string]}>()
const items = [['首页',House],['三餐',CalendarDays],['菜谱',BookOpen],['家人',UsersRound],['我的',CircleUserRound]] as const
</script>

<template>
  <nav class="dailyNav" aria-label="主要栏目">
    <button v-for="[name,icon] in items" :key="name" :aria-current="active===name?'page':undefined" @click="$emit('navigate',name)">
      <component :is="icon"/>{{name}}
    </button>
  </nav>
</template>
