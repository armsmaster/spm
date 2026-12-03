<template>
  <div v-loading="loading">
    <p class="muted intro">
      Классификация по формуле выплат — единая для всех эмитентов, независимо от того, как продукт называют в рекламе.
      Её используют фильтры, сводка и формат загрузки (поле <span class="mono">classification.product_type</span>).
    </p>
    <div class="types">
      <el-card v-for="t in reference.ref?.product_types ?? []" :key="t.code" shadow="never" class="type">
        <template #header>
          <div class="th">
            <div>
              <span class="num">{{ t.num }}</span>
              <b>{{ t.title }}</b>
              <div class="mono code">{{ t.code }}</div>
            </div>
            <router-link :to="{ path: '/market/products', query: { product_type: t.code } }">
              <el-button size="small">{{ counts[t.code] ?? 0 }} выпусков →</el-button>
            </router-link>
          </div>
        </template>
        <p><b>Что это.</b> {{ t.description }}</p>
        <p><b>Как распознать.</b> {{ t.identify }}</p>
        <p><b>Риски для клиента.</b> {{ t.risks }}</p>
      </el-card>
    </div>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'

import { api } from '../api'
import { loadReference, useReference } from '../ref'

const reference = useReference()
const counts = ref<Record<string, number>>({})
const loading = ref(false)

onMounted(async () => {
  loading.value = true
  try {
    await loadReference()
    const f = await api.facets()
    counts.value = Object.fromEntries(f.product_type.map((x) => [String(x.value), x.count]))
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.intro {
  max-width: 900px;
  margin-top: 0;
}
.types {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(420px, 1fr));
  gap: 16px;
}
.type p {
  font-size: 13px;
  line-height: 1.5;
  margin: 0 0 8px;
}
.th {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: flex-start;
}
.num {
  display: inline-flex;
  justify-content: center;
  align-items: center;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  background: #1f4e79;
  color: #fff;
  font-size: 12px;
  margin-right: 8px;
}
.code {
  color: #888;
  margin: 2px 0 0 30px;
}
</style>
