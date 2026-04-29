# Tailwind CSS 样式修改指南

本文档记录了前端界面中使用的所有样式类，方便后续自行修改。

---

## 1. 颜色（Color）

### 1.1 绿色系（emerald）
```
emerald-950  /* 最深，接近黑色 */
emerald-900
emerald-800  /* 深色，当前主要使用 */
emerald-700
emerald-600
emerald-500  /* 标准绿 */
emerald-400
emerald-300  /* 浅色 */
emerald-200
emerald-100
emerald-50   /* 最浅 */
```

### 1.2 青绿色系（teal）
```
teal-900 ~ teal-50（与 emerald 类似）
```

### 1.3 蓝灰色系（slate）- 用于工具/系统相关
```
slate-900  /* 最深 */
slate-800
slate-700
slate-600
slate-500
slate-400
slate-300  /* 浅色 */
slate-200
slate-100
slate-50   /* 最浅 */
```

### 1.4 文字颜色
```css
text-white          /* 白色 */
text-black          /* 黑色 */
text-emerald-800    /* 深绿色文字 */
text-emerald-200    /* 浅绿色文字 */
text-slate-600      /* 灰绿色文字 */
text-muted-foreground /* 系统默认次要文字 */
```

### 1.5 背景颜色
```css
bg-white                    /* 白色背景 */
bg-emerald-500             /* 绿色背景 */
bg-emerald-800/80           /* 半透明绿色背景（80% 透明度） */
bg-gradient-to-r from-emerald-800 to-teal-800  /* 渐变背景 */
```

### 1.6 边框颜色
```css
border-emerald-600          /* 绿色边框 */
border-emerald-700/50       /* 半透明绿色边框 */
border-white/20             /* 半透明白色边框 */
```

### 1.7 渐变背景
```css
/* 从左到右渐变 */
bg-gradient-to-r from-emerald-700 to-teal-700

/* 从上到下渐变 */
bg-gradient-to-b from-emerald-100 to-teal-100

/* 渐变方向 */
bg-gradient-to-r    /* 从左到右 → */
bg-gradient-to-l    /* 从右到左 ← */
bg-gradient-to-t    /* 从下到上 ↑ */
bg-gradient-to-b    /* 从上到下 ↓ */
bg-gradient-to-tr   /* 左下到右上 ↗ */
bg-gradient-to-br   /* 左上到右下 ↘ */
```

---

## 2. 字体（Typography）

### 2.1 字体大小
```css
text-[15px]         /* 自定义 15px */
text-xs             /* 12px */
text-sm             /* 14px */
text-base           /* 16px（默认） */
text-lg             /* 18px */
text-xl             /* 20px */
text-2xl            /* 24px */
```

### 2.2 字体粗细
```css
font-thin           /* 100 */
font-light          /* 300 */
font-normal         /* 400（默认） */
font-medium         /* 500 */
font-semibold       /* 600 */
font-bold           /* 700 */
```

---

## 3. 间距（Spacing）

### 3.1 内边距（padding）- 内容与边框的距离
```css
p-0                /* 无内边距 */
p-1                /* 4px */
p-2                /* 8px */
p-3                /* 12px */
p-4                /* 16px */
p-6                /* 24px */

/* 单边内边距 */
px-4               /* 左右 16px */
py-2               /* 上下 8px */
pt-2               /* 上 8px */
pb-3               /* 下 12px */
pl-4               /* 左 16px */
pr-4               /* 右 16px */
```

### 3.2 外边距（margin）- 元素与其他元素的距离
```css
m-0                /* 无外边距 */
m-1                /* 4px */
m-2                /* 8px */
m-4                /* 16px */
mx-auto            /* 左右自动（居中） */
my-2               /* 上下 8px */
mt-4               /* 上 16px */
mb-2               /* 下 8px */
ml-1               /* 左 4px */
mr-1               /* 右 4px */
space-y-2 > * + *  /* 子元素间垂直间距 8px */
```

---

## 4. 边框（Border）

### 4.1 边框宽度
```css
border             /* 默认 1px */
border-0           /* 无边框 */
border-2           /* 2px 边框 */
border-b           /* 仅底部边框 */
border-t           /* 仅顶部边框 */
border-l           /* 仅左边框 */
border-r           /* 仅右边框 */
```

### 4.2 圆角（rounded）
```css
rounded-none        /* 无圆角 */
rounded-sm         /* 2px 圆角 */
rounded            /* 4px 圆角（默认） */
rounded-md         /* 6px 圆角 */
rounded-lg         /* 8px 圆角 */
rounded-xl         /* 12px 圆角 */
rounded-2xl        /* 16px 圆角 */
rounded-full       /* 完全圆角（圆形） */
```

---

## 5. 阴影（Shadow）

```css
shadow-sm           /* 小阴影 */
shadow              /* 默认阴影 */
shadow-md           /* 中等阴影 */
shadow-lg           /* 大阴影 */
shadow-xl           /* 更大阴影 */
shadow-none         /* 无阴影 */
```

---

## 6. 布局（Layout）

### 6.1 Flexbox
```css
flex                /* 弹性盒子 */
flex-col            /* 垂直排列 */
flex-row            /* 水平排列 */
flex-1              /* 占据剩余空间 */
flex-shrink-0       /* 不缩小 */
flex-wrap           /* 自动换行 */
items-center        /* 垂直居中 */
items-start         /* 顶部对齐 */
items-end           /* 底部对齐 */
justify-center      /* 水平居中 */
justify-between     /* 两端对齐 */
justify-start       /* 左对齐 */
justify-end         /* 右对齐 */
gap-1               /* 元素间距 4px */
gap-2               /* 元素间距 8px */
gap-3               /* 元素间距 12px */
gap-4               /* 元素间距 16px */
```

### 6.2 Grid
```css
grid                /* 网格布局 */
grid-cols-3         /* 3 列网格 */
grid-cols-2         /* 2 列网格 */
grid-cols-4         /* 4 列网格 */
```

### 6.3 尺寸
```css
w-full              /* 100% 宽度 */
w-1                 /* 4px 宽度 */
w-2                 /* 8px 宽度 */
w-8                 /* 32px 宽度 */
w-80                /* 320px 宽度 */
h-full              /* 100% 高度 */
h-screen            /* 视口高度 */
h-8                 /* 32px 高度 */
h-10                /* 40px 高度 */
min-w-0             /* 最小宽度 0 */
min-h-0             /* 最小高度 0 */
max-w-xs            /* 最大宽度 20px */
max-w-md            /* 最大宽度 768px */
```

---

## 7. 状态（State）

### 7.1 悬停状态
```css
hover:bg-emerald-700      /* 悬停时背景变深绿 */
hover:text-white          /* 悬停时文字变白 */
hover:border-emerald-500  /* 悬停时边框变绿 */
hover:shadow-md           /* 悬停时添加阴影 */
```

### 7.2 激活/选中状态
```css
active:bg-emerald-800      /* 点击时背景 */
data-[state=active]:bg-emerald-200  /* 数据状态为 active 时 */
```

### 7.3 禁用状态
```css
disabled:opacity-50        /* 禁用时透明度 50% */
disabled:cursor-not-allowed /* 禁用时显示禁止光标 */
```

### 7.4 焦点状态
```css
focus:ring-2              /* 焦点环 2px */
focus:ring-emerald-500    /* 焦点环颜色 */
focus:outline-none        /* 无轮廓 */
```

---

## 8. 过渡（Transition）

```css
transition-all            /* 所有属性过渡 */
transition-colors         /* 仅颜色过渡 */
transition-shadow         /* 仅阴影过渡 */
duration-200              /* 过渡时长 200ms */
duration-300              /* 过渡时长 300ms */
ease-in-out               /* 缓入缓出 */
```

---

## 9. 常用组合示例

### 9.1 按钮样式
```css
"px-3 py-1 text-xs rounded-lg border transition-all duration-200"
```
- `px-3 py-1`: 内边距
- `text-xs`: 字体 12px
- `rounded-lg`: 大圆角
- `border`: 边框
- `transition-all duration-200`: 过渡效果

### 9.2 卡片样式
```css
"bg-gradient-to-r from-emerald-800/80 to-teal-800/80 border border-emerald-700 rounded-lg shadow-md"
```
- 渐变背景（半透明深绿）
- 边框
- 圆角
- 阴影

### 9.3 输入框样式
```css
"h-9 w-full rounded-lg border px-3 text-sm focus:outline-none focus:ring-2 focus:ring-emerald-500"
```
- 高度 36px
- 圆角
- 聚焦时显示绿色环

---

## 10. 本项目修改位置速查

| 位置 | 文件路径 |
|------|----------|
| 语言切换栏 | `frontend/components/chat/chat-panel.tsx` |
| 快捷指令面板 | `frontend/components/quick-commands.tsx` |
| 右侧面板 Tab | `frontend/components/chat/chat-panel.tsx` |
| 消息气泡/头像 | `frontend/components/chat/message-item.tsx` |
| 侧边栏按钮 | `frontend/components/layout/sidebar.tsx` |
| 模型选择下拉框 | `frontend/components/layout/sidebar.tsx` |
| 拖拽分隔条 | `frontend/components/chat/chat-panel.tsx` |

---

## 11. 常用工具网站

- [Tailwind CSS 官方文档](https://tailwindcss.com/docs)
- [Tailwind CSS 类名搜索](https://tailwind.build/classes)
- [颜色代码对照表](https:// Tailwind构建工具)

