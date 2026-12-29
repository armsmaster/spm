<template>
  <el-table :data="rows" size="small" class="clickable-rows" @row-click="(r: FundPoint) => emit('open', r.id)">
    <el-table-column label="Фонд" min-width="220">
      <template #default="{ row }">
        <div class="fund-cell">
          <span class="dot" :style="{ background: classColor(row.asset_class) }" />
          <div>
            <div class="fund-name">{{ row.name }}</div>
            <div class="sub">
              <span class="dot company" :style="{ background: companyColor(row.management_company) }" />
              {{ row.management_company }} · {{ title('asset_classes', row.asset_class) }}
            </div>
          </div>
        </div>
      </template>
    </el-table-column>
    <el-table-column label="Доходность" width="104" align="right">
      <template #default="{ row }"><b class="num" :class="signClass(row.return_total_pct)">{{ pct(row.return_total_pct) }}</b></template>
    </el-table-column>
    <el-table-column label="TER" width="70" align="right">
      <template #default="{ row }"><span class="num">{{ pct(row.ter_pct) }}</span></template>
    </el-table-column>
    <el-table-column label="СЧА, млрд" width="90" align="right">
      <template #default="{ row }"><span class="num">{{ fixed((row.nav_mln ?? 0) / 1000, 1) }}</span></template>
    </el-table-column>
  </el-table>
</template>

<script setup lang="ts">
import type { FundPoint } from '../api'
import { classColor, companyColor } from '../charts'
import { fixed, num, pct, signClass } from '../format'
import { title } from '../ref'

defineProps<{ rows: FundPoint[] }>()
const emit = defineEmits<{ (e: 'open', id: string): void }>()
</script>

<style scoped>
.clickable-rows :deep(tr) {
  cursor: pointer;
}
.fund-cell {
  display: flex;
  gap: 8px;
  align-items: flex-start;
  line-height: 1.3;
}
.dot {
  flex: none;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  margin-top: 5px;
}
.dot.company {
  display: inline-block;
  margin-top: 0;
}
.fund-name {
  font-weight: 500;
}
.sub {
  color: #888;
  font-size: 11px;
}
.num {
  font-variant-numeric: tabular-nums;
}
.neg {
  color: #c62828;
}
</style>
