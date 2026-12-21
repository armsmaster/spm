<template>
  <div class="stat" :class="{ clickable: !!to }" @click="to && $router.push(to)">
    <div class="stat-label">{{ label }}</div>
    <div class="stat-value">{{ value }}</div>
    <div v-if="hint" class="stat-hint">{{ hint }}</div>
  </div>
</template>

<script setup lang="ts">
defineProps<{ label: string; value: string | number; hint?: string; to?: string | Record<string, unknown> }>()
</script>

<style scoped>
.stat {
  background: #fff;
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 8px;
  padding: 12px 16px;
  min-width: 0;
}
.stat.clickable {
  cursor: pointer;
}
.stat.clickable:hover {
  border-color: var(--el-color-primary-light-5);
}
.stat-label {
  font-size: 12px;
  color: #666;
}
.stat-value {
  font-size: 24px;
  font-weight: 600;
  color: #191919;
  margin-top: 4px;
  white-space: nowrap;
}
.stat-hint {
  font-size: 12px;
  color: #666;
  margin-top: 2px;
}
</style>
