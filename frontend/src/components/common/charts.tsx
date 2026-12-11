import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { humanize } from "@/lib/format";

const axis = { stroke: "var(--muted-foreground)", fontSize: 11, tickLine: false, axisLine: false } as const;

function ChartTooltip({ active, payload, label, labelFormat }: {
  active?: boolean; payload?: { value: number }[]; label?: string; labelFormat?: (l: string) => string;
}) {
  if (!active || !payload?.length) return null;
  return (
    <div className="rounded-md border bg-popover px-2.5 py-1.5 text-xs shadow-md">
      <p className="text-muted-foreground">{labelFormat ? labelFormat(String(label)) : label}</p>
      <p className="font-semibold tabular-nums">{payload[0].value}</p>
    </div>
  );
}

const shortDate = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString(undefined, { day: "numeric", month: "short" });

export function TrendChart({ data }: { data: { date: string; count: number }[] }) {
  return (
    <ResponsiveContainer width="100%" height={220}>
      <AreaChart data={data} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}>
        <CartesianGrid stroke="var(--border)" vertical={false} />
        <XAxis dataKey="date" {...axis} tickFormatter={shortDate} interval="preserveStartEnd" minTickGap={24} />
        <YAxis {...axis} allowDecimals={false} width={44} />
        <Tooltip content={<ChartTooltip labelFormat={shortDate} />} cursor={{ stroke: "var(--border)" }} />
        <Area type="monotone" dataKey="count" stroke="var(--chart-1)" strokeWidth={2} fill="var(--chart-1)" fillOpacity={0.08} />
      </AreaChart>
    </ResponsiveContainer>
  );
}

const BAND_COLORS = ["var(--success)", "var(--chart-1)", "var(--warning)", "var(--chart-5)"];

export function DistributionChart({ data, colorByIndex = false, labelFormat }: {
  data: { label: string; count: number }[]; colorByIndex?: boolean; labelFormat?: (l: string) => string;
}) {
  const rows = data.map((d) => ({ ...d, name: labelFormat ? labelFormat(d.label) : d.label }));
  return (
    <ResponsiveContainer width="100%" height={Math.max(160, rows.length * 38)}>
      <BarChart data={rows} layout="vertical" margin={{ top: 0, right: 16, left: 0, bottom: 0 }}>
        <XAxis type="number" {...axis} allowDecimals={false} hide />
        <YAxis type="category" dataKey="name" {...axis} width={130} />
        <Tooltip content={<ChartTooltip />} cursor={{ fill: "var(--muted)" }} />
        <Bar dataKey="count" radius={[0, 4, 4, 0]} barSize={18}>
          {rows.map((_, i) => <Cell key={i} fill={colorByIndex ? BAND_COLORS[i % BAND_COLORS.length] : "var(--chart-1)"} />)}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

export function WeeklyChart({ data }: { data: { week_start: string; count: number }[] }) {
  return (
    <ResponsiveContainer width="100%" height={200}>
      <BarChart data={data} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}>
        <CartesianGrid stroke="var(--border)" vertical={false} />
        <XAxis dataKey="week_start" {...axis} tickFormatter={shortDate} />
        <YAxis {...axis} allowDecimals={false} width={44} />
        <Tooltip content={<ChartTooltip labelFormat={(l) => `Week of ${shortDate(l)}`} />} cursor={{ fill: "var(--muted)" }} />
        <Bar dataKey="count" fill="var(--chart-1)" radius={[4, 4, 0, 0]} barSize={22} />
      </BarChart>
    </ResponsiveContainer>
  );
}

export const statusLabel = (s: string) => humanize(s);

export function DailyMinutesChart({ data }: { data: { date: string; minutes: number }[] }) {
  const rows = data.map((d) => ({ ...d, label: new Date(`${d.date}T00:00:00`).toLocaleDateString(undefined, { weekday: "short" }) }));
  return (
    <ResponsiveContainer width="100%" height={160}>
      <BarChart data={rows} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}>
        <CartesianGrid stroke="var(--border)" vertical={false} />
        <XAxis dataKey="label" {...axis} />
        <YAxis {...axis} allowDecimals={false} width={44} />
        <Tooltip content={<ChartTooltip />} cursor={{ fill: "var(--muted)" }} />
        <Bar dataKey="minutes" fill="var(--chart-1)" radius={[4, 4, 0, 0]} barSize={20} />
      </BarChart>
    </ResponsiveContainer>
  );
}

/** One series per day. Bars for short ranges (each day is a mark), an area for long ones (the trend is the point).
 *  Single hue (--chart-1, validated against both surfaces); the card title names the series, so no legend. */
export function DailySeriesChart({ data, dataKey, unit, height = 220 }: {
  data: { date: string }[]; dataKey: string; unit: string; height?: number;
}) {
  const fmt = (l: string) => new Date(`${l}T00:00:00`).toLocaleDateString(undefined, { weekday: "short", day: "numeric", month: "short" });
  const tip = <ChartTooltip labelFormat={fmt} />;
  const common = { data, margin: { top: 8, right: 8, left: -20, bottom: 0 } };
  const axes = (
    <>
      <CartesianGrid stroke="var(--border)" vertical={false} />
      <XAxis dataKey="date" {...axis} tickFormatter={shortDate} interval="preserveStartEnd" minTickGap={24} />
      <YAxis {...axis} allowDecimals={false} width={44} />
    </>
  );
  return (
    <figure aria-label={`${unit} per day`}>
      <ResponsiveContainer width="100%" height={height}>
        {data.length <= 45 ? (
          <BarChart {...common}>
            {axes}
            <Tooltip content={tip} cursor={{ fill: "var(--muted)" }} />
            <Bar dataKey={dataKey} name={unit} fill="var(--chart-1)" radius={[4, 4, 0, 0]} maxBarSize={22} />
          </BarChart>
        ) : (
          <AreaChart {...common}>
            {axes}
            <Tooltip content={tip} cursor={{ stroke: "var(--border)" }} />
            <Area type="monotone" dataKey={dataKey} name={unit} stroke="var(--chart-1)" strokeWidth={2} fill="var(--chart-1)" fillOpacity={0.08} />
          </AreaChart>
        )}
      </ResponsiveContainer>
    </figure>
  );
}
