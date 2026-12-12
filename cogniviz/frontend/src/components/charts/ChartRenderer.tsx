import { useEffect, useRef } from 'react';
import * as echarts from 'echarts';
import Plotly from 'plotly.js-dist-min';
import type { ChartDataPayload, ChartType } from '../../types';

const PALETTE = [
  '#6d8cff',
  '#38bdf8',
  '#34d399',
  '#fbbf24',
  '#f472b6',
  '#a78bfa',
  '#fb7185',
  '#2dd4bf',
];

interface ChartRendererProps {
  chartType: ChartType;
  data: ChartDataPayload | null | undefined;
  height?: number | string;
  title?: string;
}

export function ChartRenderer({
  chartType,
  data,
  height = 300,
  title,
}: ChartRendererProps) {
  const echartsRef = useRef<HTMLDivElement | null>(null);
  const plotlyRef = useRef<HTMLDivElement | null>(null);

  const usePlotly = chartType === 'box' || chartType === 'geo';

  useEffect(() => {
    if (!data || data.empty || chartType === 'kpi' || usePlotly || !echartsRef.current) {
      return;
    }

    const instance = echarts.init(echartsRef.current, undefined, { renderer: 'canvas' });
    const baseText = { color: '#94a3b8', fontSize: 11 };
    const splitLine = { lineStyle: { color: '#1f242c' } };

    let option: echarts.EChartsOption = {};

    if (chartType === 'bar' || chartType === 'histogram') {
      option = {
        color: PALETTE,
        backgroundColor: 'transparent',
        tooltip: { trigger: 'axis', backgroundColor: '#111418', borderColor: '#2a313c', textStyle: { color: '#e2e8f0' } },
        grid: { left: 48, right: 20, top: title ? 36 : 20, bottom: 48 },
        xAxis: {
          type: 'category',
          data: data.categories ?? [],
          axisLabel: { ...baseText, rotate: (data.categories?.length ?? 0) > 8 ? 25 : 0 },
          axisLine: { lineStyle: { color: '#2a313c' } },
        },
        yAxis: {
          type: 'value',
          name: data.y_label ?? '',
          nameTextStyle: baseText,
          axisLabel: baseText,
          splitLine,
        },
        series: (data.series ?? []).map((s) => ({
          name: s.name,
          type: 'bar',
          data: s.data,
          barMaxWidth: 42,
          itemStyle: { borderRadius: [4, 4, 0, 0] },
        })),
      };
    } else if (chartType === 'line' || chartType === 'area') {
      option = {
        color: PALETTE,
        backgroundColor: 'transparent',
        tooltip: { trigger: 'axis', backgroundColor: '#111418', borderColor: '#2a313c', textStyle: { color: '#e2e8f0' } },
        legend: (data.series?.length ?? 0) > 1 ? { textStyle: baseText, top: 0 } : undefined,
        grid: { left: 52, right: 20, top: (data.series?.length ?? 0) > 1 ? 36 : 20, bottom: 44 },
        xAxis: {
          type: 'category',
          data: data.categories ?? [],
          axisLabel: { ...baseText, rotate: (data.categories?.length ?? 0) > 10 ? 25 : 0 },
          axisLine: { lineStyle: { color: '#2a313c' } },
        },
        yAxis: {
          type: 'value',
          axisLabel: baseText,
          splitLine,
        },
        series: (data.series ?? []).map((s, idx) => ({
          name: s.name,
          type: 'line',
          smooth: true,
          data: s.data,
          lineStyle: { width: 2.5, type: idx === 1 && s.name.toLowerCase().includes('forecast') ? 'dashed' : 'solid' },
          areaStyle: chartType === 'area' ? { opacity: 0.22 } : undefined,
        })),
      };
    } else if (chartType === 'pie' || chartType === 'doughnut') {
      const cats = data.categories ?? [];
      const vals = data.series?.[0]?.data ?? [];
      option = {
        color: PALETTE,
        backgroundColor: 'transparent',
        tooltip: { trigger: 'item', backgroundColor: '#111418', borderColor: '#2a313c', textStyle: { color: '#e2e8f0' } },
        legend: { orient: 'vertical', right: 8, top: 'middle', textStyle: baseText },
        series: [
          {
            type: 'pie',
            radius: chartType === 'doughnut' ? ['44%', '74%'] : '72%',
            center: ['38%', '50%'],
            label: { show: false },
            data: cats.map((name, idx) => ({ name, value: vals[idx] ?? 0 })),
          },
        ],
      };
    } else if (chartType === 'scatter') {
      const pts = data.points ?? [];
      const groups = data.groups ?? [];
      const seriesMap = new Map<string, Array<[number, number]>>();
      if (groups.length === pts.length && groups.length > 0) {
        pts.forEach((pt, idx) => {
          const g = groups[idx];
          if (!seriesMap.has(g)) seriesMap.set(g, []);
          seriesMap.get(g)!.push(pt);
        });
      } else {
        seriesMap.set('Data Points', pts);
      }

      option = {
        color: PALETTE,
        backgroundColor: 'transparent',
        tooltip: { trigger: 'item', backgroundColor: '#111418', borderColor: '#2a313c', textStyle: { color: '#e2e8f0' } },
        legend: seriesMap.size > 1 ? { textStyle: baseText, top: 0 } : undefined,
        grid: { left: 52, right: 20, top: seriesMap.size > 1 ? 36 : 20, bottom: 44 },
        xAxis: { type: 'value', name: data.x_label ?? '', nameTextStyle: baseText, axisLabel: baseText, splitLine },
        yAxis: { type: 'value', name: data.y_label ?? '', nameTextStyle: baseText, axisLabel: baseText, splitLine },
        series: Array.from(seriesMap.entries()).map(([name, points]) => ({
          name,
          type: 'scatter',
          symbolSize: 8,
          data: points,
        })),
      };
    } else if (chartType === 'heatmap') {
      const xCats = data.x_categories ?? [];
      const yCats = data.y_categories ?? [];
      const mat = data.matrix ?? [];
      const flat: Array<[number, number, number]> = [];
      let minV = Infinity;
      let maxV = -Infinity;
      mat.forEach((row, yi) => {
        row.forEach((val, xi) => {
          flat.push([xi, yi, val]);
          if (val < minV) minV = val;
          if (val > maxV) maxV = val;
        });
      });
      option = {
        backgroundColor: 'transparent',
        tooltip: { position: 'top', backgroundColor: '#111418', borderColor: '#2a313c', textStyle: { color: '#e2e8f0' } },
        grid: { left: 85, right: 25, top: 15, bottom: 60 },
        xAxis: { type: 'category', data: xCats, axisLabel: { ...baseText, rotate: 30 } },
        yAxis: { type: 'category', data: yCats, axisLabel: baseText },
        visualMap: {
          min: Number.isFinite(minV) ? minV : -1,
          max: Number.isFinite(maxV) ? maxV : 1,
          calculable: true,
          orient: 'horizontal',
          left: 'center',
          bottom: 0,
          textStyle: baseText,
          inRange: { color: ['#1e3a8a', '#1e293b', '#6d8cff', '#34d399'] },
        },
        series: [
          {
            type: 'heatmap',
            data: flat,
            label: { show: xCats.length <= 8, color: '#e2e8f0', fontSize: 10 },
          },
        ],
      };
    }

    instance.setOption(option);
    const resizeObserver = new ResizeObserver(() => instance.resize());
    resizeObserver.observe(echartsRef.current);

    return () => {
      resizeObserver.disconnect();
      instance.dispose();
    };
  }, [chartType, data, title, usePlotly]);

  useEffect(() => {
    if (!data || data.empty || !usePlotly || !plotlyRef.current) return;
    const node = plotlyRef.current;

    if (chartType === 'box') {
      const traces = (data.box_groups ?? []).map((grp, idx) => ({
        type: 'box' as const,
        name: grp.name,
        y: grp.values,
        marker: { color: PALETTE[idx % PALETTE.length] },
      }));
      Plotly.newPlot(
        node,
        traces,
        {
          paper_bgcolor: 'rgba(0,0,0,0)',
          plot_bgcolor: 'rgba(0,0,0,0)',
          font: { color: '#94a3b8', size: 11 },
          margin: { t: 20, r: 20, b: 45, l: 48 },
          yaxis: { title: { text: data.y_label ?? '' }, gridcolor: '#1f242c' },
          xaxis: { gridcolor: '#1f242c' },
          showlegend: false,
        },
        { responsive: true, displayModeBar: false },
      );
    } else if (chartType === 'geo') {
      const locations = data.categories ?? [];
      const values = data.series?.[0]?.data ?? [];
      Plotly.newPlot(
        node,
        [
          {
            type: 'choropleth',
            locationmode: 'country names',
            locations,
            z: values,
            text: locations,
            colorscale: [
              [0, '#1e293b'],
              [0.5, '#3b4f8a'],
              [1, '#6d8cff'],
            ],
            colorbar: { tickfont: { color: '#94a3b8' } },
          } as Plotly.Data,
        ],
        {
          paper_bgcolor: 'rgba(0,0,0,0)',
          plot_bgcolor: 'rgba(0,0,0,0)',
          font: { color: '#94a3b8', size: 11 },
          margin: { t: 10, r: 10, b: 10, l: 10 },
          geo: {
            bgcolor: 'rgba(0,0,0,0)',
            showframe: false,
            showcoastlines: true,
            coastlinecolor: '#2a313c',
            landcolor: '#171b21',
            projection: { type: 'natural earth' },
          },
        },
        { responsive: true, displayModeBar: false },
      );
    }

    return () => {
      Plotly.purge(node);
    };
  }, [chartType, data, usePlotly]);

  if (!data || data.empty) {
    return (
      <div
        className="flex items-center justify-center rounded-lg border border-dashed border-surface-700 text-xs text-slate-500"
        style={{ height }}
      >
        {data?.error ? `Chart error: ${data.error}` : 'No matching data to display'}
      </div>
    );
  }

  if (chartType === 'kpi') {
    return (
      <div className="flex h-full flex-col justify-between rounded-lg bg-surface-800/60 p-4">
        <span className="text-xs font-medium uppercase tracking-wider text-slate-400">
          {data.label ?? title ?? 'Metric'}
        </span>
        <div className="my-2 text-3xl font-bold tracking-tight text-white">
          {data.formatted_value ?? data.value ?? 0}
        </div>
        <span className="text-xs text-slate-500">
          Based on {(data.row_count ?? 0).toLocaleString()} records
        </span>
      </div>
    );
  }

  if (usePlotly) {
    return (
      <div className="flex flex-col" style={{ height }}>
        <div ref={plotlyRef} className="h-full w-full" />
        {chartType === 'geo' && (data.rows?.length ?? 0) > 0 && (
          <div className="mt-1 flex flex-wrap gap-2 text-[11px] text-slate-400">
            {data.rows!.slice(0, 5).map((r) => (
              <span key={r.label} className="rounded bg-surface-800 px-2 py-0.5">
                {r.label}: <strong className="text-slate-200">{r.value.toLocaleString()}</strong>
              </span>
            ))}
          </div>
        )}
      </div>
    );
  }

  return <div ref={echartsRef} style={{ height, width: '100%' }} />;
}
