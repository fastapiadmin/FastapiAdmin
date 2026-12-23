<template>
  <div class="home-calendar">
    <ElCalendar v-model="currentDate">
      <template #date-cell="{ data }">
        <div
          class="home-calendar__cell relative flex h-full min-h-14 max-h-20 flex-col overflow-hidden p-0.5 cursor-pointer"
          :class="{ 'is-selected': data.isSelected }"
          @click="handleCellClick(data.day)"
        >
          <p class="absolute right-0.5 top-0.5 text-[12px] leading-none opacity-80">
            {{ formatDate(data.day) }}
          </p>
          <div class="mt-4 flex max-h-12 w-full flex-col gap-px overflow-y-auto pr-0.5">
            <div
              v-for="event in getEvents(data.day)"
              :key="`${event.date}-${event.content}`"
              @click.stop="handleEventClick(event)"
            >
              <div
                class="min-w-0 overflow-hidden text-ellipsis whitespace-nowrap rounded px-1 py-px text-[12px] leading-snug font-medium hover:opacity-80"
                :class="[event.bgClass, event.textClass]"
                :title="event.content"
              >
                {{ event.shortContent || event.content }}
              </div>
            </div>
          </div>
        </div>
      </template>
    </ElCalendar>

    <FaDialog v-model="dialogVisible" :title="dialogTitle" width="600px" @closed="resetForm">
      <ElForm :model="eventForm" label-width="96px">
        <ElFormItem label="活动标题" required>
          <ElInput v-model="eventForm.content" placeholder="请输入活动标题" />
        </ElFormItem>
        <ElFormItem label="事件颜色">
          <ElRadioGroup v-model="eventForm.type">
            <ElRadio v-for="et in eventTypes" :key="et.value" :value="et.value">
              {{ et.label }}
            </ElRadio>
          </ElRadioGroup>
        </ElFormItem>
        <ElFormItem label="开始日期" required>
          <ElDatePicker
            v-model="eventForm.date"
            class="w-full"
            type="date"
            placeholder="选择日期"
            format="YYYY-MM-DD"
            value-format="YYYY-MM-DD"
          />
        </ElFormItem>
        <ElFormItem label="结束日期">
          <ElDatePicker
            v-model="eventForm.endDate"
            class="w-full"
            type="date"
            placeholder="选择结束日期"
            format="YYYY-MM-DD"
            value-format="YYYY-MM-DD"
            :min-date="eventForm.date"
          />
        </ElFormItem>
      </ElForm>
      <template #footer>
        <span class="dialog-footer">
          <ElButton v-if="isEditing" type="danger" @click="handleDeleteEvent">删除</ElButton>
          <ElButton type="primary" @click="handleSaveEvent">
            {{ isEditing ? "更新" : "添加" }}
          </ElButton>
        </span>
      </template>
    </FaDialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, watch } from "vue";
import dayjs from "dayjs";

defineOptions({ name: "FaCalendar" });

interface CalendarEvent {
  date: string;
  endDate?: string;
  content: string;
  shortContent?: string;
  type?: "primary" | "success" | "warning" | "danger";
  bgClass?: string;
  textClass?: string;
}

interface Props {
  initialEvents?: CalendarEvent[];
  readonly?: boolean;
  demo?: boolean;
}

const props = withDefaults(defineProps<Props>(), {
  initialEvents: () => [],
  readonly: false,
  demo: true,
});

const eventTypes = [
  { label: "基本", value: "primary" },
  { label: "成功", value: "success" },
  { label: "警告", value: "warning" },
  { label: "危险", value: "danger" },
] as const;

const d = (dayOfMonth: number) => dayjs().date(dayOfMonth).format("YYYY-MM-DD");

const currentDate = ref(
  props.initialEvents[0]?.date ? new Date(props.initialEvents[0].date) : new Date()
);
const dialogVisible = ref(false);
const dialogTitle = ref("添加事件");
const editingEventIndex = ref<number>(-1);

const defaultEvents: CalendarEvent[] = [
  { date: d(3), content: "产品需求评审", type: "primary" },
  { date: d(5), endDate: d(7), content: "项目周报会议（跨日期）", type: "primary" },
  { date: d(10), content: "瑜伽课程", type: "success" },
  { date: d(15), content: "团队建设活动", type: "primary" },
  { date: d(20), content: "代码评审", type: "danger" },
  { date: d(20), content: "团队午餐", type: "primary" },
  { date: d(20), content: "项目进度汇报", type: "warning" },
  { date: d(Math.min(28, dayjs().daysInMonth())), content: "月度总结会", type: "warning" },
];

const events = ref<CalendarEvent[]>(
  props.demo
    ? props.initialEvents.length
      ? [...props.initialEvents]
      : defaultEvents
    : [...props.initialEvents]
);

watch(
  () => props.initialEvents,
  (next) => {
    events.value = [...next];
    if (next.length) currentDate.value = new Date(next[0]!.date);
  },
  { deep: true }
);

const eventForm = ref<CalendarEvent>({
  date: "",
  endDate: "",
  content: "",
  type: "primary",
});

const isEditing = computed(() => editingEventIndex.value >= 0);

const formatDate = (date: string) => date.split("-")[2];

const getEventClasses = (type: CalendarEvent["type"] = "primary") => {
  const classMap = {
    primary: { bgClass: "bg-theme/12", textClass: "text-theme" },
    success: { bgClass: "bg-success/12", textClass: "text-success" },
    warning: { bgClass: "bg-warning/12", textClass: "text-warning" },
    danger: { bgClass: "bg-danger/12", textClass: "text-danger" },
  };
  return classMap[type];
};

const getEvents = (day: string) => {
  return events.value
    .filter((event) => {
      const eventDate = new Date(event.date);
      const cellDate = new Date(day);
      const endDate = event.endDate ? new Date(event.endDate) : new Date(event.date);
      return cellDate >= eventDate && cellDate <= endDate;
    })
    .map((event) => {
      const { bgClass, textClass } = getEventClasses(event.type);
      return { ...event, bgClass, textClass };
    });
};

const resetForm = () => {
  eventForm.value = {
    date: "",
    endDate: "",
    content: "",
    type: "primary",
  };
  editingEventIndex.value = -1;
};

const handleCellClick = (day: string) => {
  if (props.readonly) return;
  dialogTitle.value = "添加事件";
  eventForm.value = {
    date: day,
    content: "",
    type: "primary",
  };
  editingEventIndex.value = -1;
  dialogVisible.value = true;
};

const handleEventClick = (event: CalendarEvent) => {
  if (props.readonly) return;
  dialogTitle.value = "编辑事件";
  eventForm.value = { ...event };
  editingEventIndex.value = events.value.findIndex(
    (e) => e.date === event.date && e.content === event.content
  );
  dialogVisible.value = true;
};

const handleSaveEvent = () => {
  if (!eventForm.value.content || !eventForm.value.date) return;
  if (isEditing.value) {
    events.value[editingEventIndex.value] = { ...eventForm.value };
  } else {
    events.value.push({ ...eventForm.value });
  }
  dialogVisible.value = false;
  resetForm();
};

const handleDeleteEvent = () => {
  if (isEditing.value) {
    events.value.splice(editingEventIndex.value, 1);
    dialogVisible.value = false;
    resetForm();
  }
};
</script>

<style scoped>
/* 例外：ElCalendar 无 header/body/单元格高度公开 API；仅做日历展示适配 */
.home-calendar {
  width: 100%;
  min-width: 0;

  --el-calendar-selected-bg-color: var(--el-color-warning-light-9);
  --el-calendar-header-border-bottom: none;
}

:deep(.el-calendar__header) {
  padding: 6px 4px;
}

:deep(.el-calendar__title) {
  font-size: 14px;
  font-weight: 600;
}

:deep(.el-calendar__header .el-button) {
  padding: 4px 8px;
}

:deep(.el-calendar__header .el-button-group) {
  display: inline-flex;
  gap: 8px;
}

:deep(.el-calendar__header .el-button-group > .el-button) {
  margin: 0;
}

:deep(.el-calendar__body) {
  padding: 2px 0 4px;
}

:deep(.el-calendar-table thead th) {
  padding: 4px 0;
  font-size: 12px;
  font-weight: 500;
}

:deep(.el-calendar-day) {
  height: auto;
  min-height: 3rem;
  padding: 0;
}

:deep(.el-calendar-day:hover) {
  background-color: transparent;
}
</style>
