import { rgba } from './lca-theme.js';
import { shortConsultancyName } from './analytics/formatters.js';

function baseTextStyle(theme) {
  return { fontFamily: theme.fontSans, color: theme.ink };
}

function baseTooltip(theme, extra = {}) {
  return {
    confine: true,
    backgroundColor: theme.tooltipBg,
    borderColor: theme.tooltipBorder,
    borderWidth: 1,
    textStyle: { color: theme.ink, fontFamily: theme.fontSans, fontSize: 12 },
    ...extra
  };
}

function valueAxis(theme, extra = {}) {
  return {
    type: 'value',
    splitLine: { lineStyle: { color: theme.chartGrid } },
    axisLabel: { color: theme.chartAxis, fontSize: 10, ...extra.axisLabel },
    nameTextStyle: { fontSize: 10, color: theme.chartAxis, ...extra.nameTextStyle },
    ...extra
  };
}

function categoryAxis(theme, data, extra = {}) {
  return {
    type: 'category',
    data,
    axisLine: { lineStyle: { color: theme.border }, ...extra.axisLine },
    axisLabel: { color: theme.chartAxis, fontSize: 10, ...extra.axisLabel },
    ...extra
  };
}

function horizontalCategoryAxis(theme, data, labelStyle = {}) {
  return {
    type: 'category',
    data,
    axisLine: { show: false },
    axisTick: { show: false },
    axisLabel: { fontSize: 11, color: theme.ink, ...labelStyle }
  };
}

export function buildTimeRangeZoom(start, theme) {
  return [
    {
      type: 'inside',
      start,
      end: 100,
      zoomOnMouseWheel: 'shift',
      moveOnMouseMove: true,
      moveOnMouseWheel: false
    },
    {
      type: 'slider',
      height: 22,
      bottom: 4,
      start,
      end: 100,
      borderColor: theme.border,
      backgroundColor: theme.surfaceMuted,
      fillerColor: rgba(theme.brand, 0.14),
      handleStyle: { color: theme.brand, borderColor: theme.brand },
      dataBackground: {
        lineStyle: { color: theme.chartNeutral2, width: 1 },
        areaStyle: { color: theme.chartNeutral1, opacity: 0.45 }
      },
      selectedDataBackground: {
        lineStyle: { color: theme.brand, width: 1 },
        areaStyle: { color: theme.brandSoft, opacity: 0.6 }
      },
      textStyle: { color: theme.chartAxis, fontSize: 10 }
    }
  ];
}

export function buildCaseFlowChart({ mode, monthly, annual, highlightLabel, hasHighlight }, theme) {
  const hlColor = hasHighlight ? theme.brand : theme.chartNeutral3;

  if (mode === 'mensal') {
    const areaGradient = typeof globalThis.echarts?.graphic?.LinearGradient === 'function'
      ? new globalThis.echarts.graphic.LinearGradient(0, 0, 0, 1, [
        { offset: 0, color: rgba(theme.chartNeutral2, 0.26) },
        { offset: 1, color: rgba(theme.chartNeutral2, 0.02) }
      ])
      : rgba(theme.chartNeutral2, 0.14);

    return {
      textStyle: baseTextStyle(theme),
      tooltip: baseTooltip(theme, {
        trigger: 'axis',
        axisPointer: { type: 'cross', lineStyle: { color: theme.chartNeutral2, type: 'dashed' } }
      }),
      grid: { left: 42, right: 24, top: 20, bottom: 52 },
      xAxis: categoryAxis(theme, monthly.labels),
      yAxis: valueAxis(theme),
      dataZoom: buildTimeRangeZoom(64, theme),
      series: [
        {
          name: 'Autuações CADE',
          type: 'line',
          smooth: 0.25,
          symbol: 'none',
          lineStyle: { color: theme.chartNeutral3, width: 1.8 },
          areaStyle: { color: areaGradient },
          data: monthly.totals,
          markLine: {
            silent: true,
            symbol: 'none',
            lineStyle: { color: theme.alert, type: 'dashed', width: 1.2 },
            label: {
              formatter: `Média: ${Number(monthly.mean || 0).toLocaleString('pt-BR', { maximumFractionDigits: 1 })}`,
              color: theme.alertStrong,
              fontSize: 10,
              position: 'insideEndTop'
            },
            data: [{ yAxis: monthly.mean || 0 }]
          }
        },
        {
          name: `Casos ${highlightLabel}`,
          type: 'bar',
          barMaxWidth: 6,
          itemStyle: { color: hlColor, borderRadius: [2, 2, 0, 0] },
          data: monthly.highlight
        }
      ]
    };
  }

  return {
    textStyle: baseTextStyle(theme),
    tooltip: baseTooltip(theme, { trigger: 'axis', axisPointer: { type: 'shadow' } }),
    legend: { type: 'scroll', top: 0, right: 0, textStyle: { fontSize: 10, color: theme.chartAxis } },
    grid: { left: 42, right: 44, top: 30, bottom: 52 },
    xAxis: categoryAxis(theme, annual.years),
    yAxis: [
      valueAxis(theme),
      { type: 'value', max: 100, axisLabel: { formatter: '{value}%', color: hlColor, fontSize: 10 }, splitLine: { show: false } }
    ],
    dataZoom: buildTimeRangeZoom(0, theme),
    series: [
      { name: 'AC Sumário', type: 'bar', stack: 'rito', itemStyle: { color: theme.chartNeutral1 }, data: annual.sumario },
      { name: 'AC Ordinário', type: 'bar', stack: 'rito', itemStyle: { color: theme.chartNeutral2 }, data: annual.ordinario },
      { name: 'IA / PA', type: 'bar', stack: 'rito', itemStyle: { color: theme.chartNeutral3, borderRadius: [3, 3, 0, 0] }, data: annual.iapa },
      {
        name: `Share ${highlightLabel}`,
        type: 'line',
        yAxisIndex: 1,
        smooth: true,
        symbolSize: 6,
        itemStyle: { color: hlColor },
        lineStyle: { width: 2.5, color: hlColor },
        data: annual.share
      }
    ]
  };
}

export function buildCaseStagesChart({ composition }, theme) {
  return {
    textStyle: baseTextStyle(theme),
    tooltip: baseTooltip(theme, { trigger: 'axis', axisPointer: { type: 'shadow' } }),
    legend: { type: 'scroll', bottom: 0, textStyle: { fontSize: 10, color: theme.chartAxis } },
    grid: { left: 86, right: 20, top: 10, bottom: 56 },
    xAxis: valueAxis(theme),
    yAxis: horizontalCategoryAxis(theme, composition.map(item => item.label), { fontWeight: 600 }),
    series: [
      { name: 'Encerrado', type: 'bar', stack: 'st', barWidth: 20, itemStyle: { color: theme.chartNeutral1 }, data: composition.map(item => item.encerrado) },
      { name: 'Em tramitação', type: 'bar', stack: 'st', itemStyle: { color: theme.brand }, data: composition.map(item => item.tramitacao) },
      { name: 'Sem prova de encerramento', type: 'bar', stack: 'st', itemStyle: { color: theme.chartNeutral2, borderRadius: [0, 4, 4, 0] }, data: composition.map(item => item.semProva) }
    ]
  };
}

export function buildMarketShareChart({ years, series, isHighlighted }, theme) {
  return {
    textStyle: baseTextStyle(theme),
    tooltip: baseTooltip(theme, { trigger: 'axis', axisPointer: { type: 'cross' } }),
    grid: { left: 40, right: 72, top: 16, bottom: 52 },
    xAxis: categoryAxis(theme, years),
    yAxis: valueAxis(theme, { axisLabel: { formatter: '{value}%', color: theme.chartAxis, fontSize: 10 } }),
    dataZoom: buildTimeRangeZoom(0, theme),
    series: series.map((item, idx) => {
      const highlighted = isHighlighted(item.name);
      return {
        name: shortConsultancyName(item.name),
        type: 'line',
        smooth: 0.3,
        symbolSize: highlighted ? 6 : 4,
        z: highlighted ? 10 : idx + 1,
        emphasis: { focus: 'series' },
        endLabel: {
          show: true,
          formatter: '{a}',
          fontSize: 10,
          color: highlighted ? theme.brand : theme.chartAxis,
          fontWeight: highlighted ? 700 : 500
        },
        lineStyle: { width: highlighted ? 3 : 1.5, color: highlighted ? theme.brand : theme.chartNeutral1 },
        itemStyle: { color: highlighted ? theme.brand : theme.chartNeutral2 },
        data: item.data
      };
    })
  };
}

export function buildConsultancyActivityChart({ consultancies, isHighlighted }, theme) {
  const top10 = [...consultancies.slice(0, 10)].reverse();
  const maxShare = Math.max(42, ...top10.map(c => Math.ceil((c.share || 0) + 6)));
  const names = top10.map(c => shortConsultancyName(c.name));

  return {
    textStyle: baseTextStyle(theme),
    tooltip: baseTooltip(theme, { trigger: 'item' }),
    grid: [
      { left: 102, right: '32%', top: 24, bottom: 20 },
      { left: '72%', right: 16, top: 24, bottom: 20 }
    ],
    xAxis: [
      valueAxis(theme, { gridIndex: 0, max: maxShare, axisLabel: { formatter: '{value}%', fontSize: 10, color: theme.chartAxis } }),
      {
        gridIndex: 1,
        type: 'category',
        data: ['Docs', 'Reuniões'],
        axisLine: { show: false },
        axisTick: { show: false },
        axisLabel: { fontSize: 10, color: theme.inkMuted, fontWeight: 600 },
        position: 'top'
      }
    ],
    yAxis: [
      { gridIndex: 0, ...horizontalCategoryAxis(theme, names, { fontWeight: 500 }) },
      { gridIndex: 1, type: 'category', data: names, show: false }
    ],
    series: [
      {
        name: 'Share (%)',
        type: 'bar',
        xAxisIndex: 0,
        yAxisIndex: 0,
        barWidth: 14,
        label: { show: true, position: 'right', formatter: '{c}%', fontSize: 10, color: theme.inkMuted },
        data: top10.map(c => ({
          value: c.share,
          name: c.name,
          itemStyle: {
            color: isHighlighted(c.name) ? theme.brand : theme.chartNeutral1,
            borderRadius: [0, 4, 4, 0]
          }
        }))
      },
      {
        name: 'Intensidade',
        type: 'scatter',
        xAxisIndex: 1,
        yAxisIndex: 1,
        symbolSize: val => Math.max(8, Math.min(24, Math.sqrt(val[2] || 0) * 1.3)),
        tooltip: {
          formatter: params => {
            const label = params.value[0] === 0 ? 'Documentos' : 'Reuniões';
            const actor = top10[params.value[1]]?.name || '';
            return `<strong>${actor}</strong><br/>${label}: ${params.value[2]}`;
          }
        },
        data: top10.flatMap((c, idx) => [
          { value: [0, idx, c.docs], itemStyle: { color: isHighlighted(c.name) ? theme.brand : theme.chartNeutral2, opacity: 0.88 } },
          { value: [1, idx, c.meetings], itemStyle: { color: isHighlighted(c.name) ? theme.alert : theme.chartNeutral1, opacity: 0.92 } }
        ])
      }
    ]
  };
}

export function buildEngagementTimelineChart({ mode, consultancies, ganttCases, overallEntryMedian, isHighlighted }, theme) {
  if (mode === 'range') {
    const list = [...consultancies.filter(c => c.entryMed > 0 || c.durMed > 0).slice(0, 8)].reverse();
    return {
      textStyle: baseTextStyle(theme),
      tooltip: baseTooltip(theme, {
        formatter: p => `<strong>${p.name}</strong><br/>Entrada mediana: ${p.value[1]}d<br/>Saída mediana: ${p.value[2]}d`
      }),
      grid: { left: 105, right: 24, top: 20, bottom: 32 },
      xAxis: valueAxis(theme, { name: 'Dias desde autuação', nameLocation: 'middle', nameGap: 22 }),
      yAxis: horizontalCategoryAxis(theme, list.map(c => shortConsultancyName(c.name))),
      series: [{
        type: 'custom',
        renderItem: (params, api) => {
          const y = api.coord([0, api.value(0)])[1];
          const start = api.coord([api.value(1), api.value(0)])[0];
          const end = api.coord([api.value(2), api.value(0)])[0];
          const highlighted = isHighlighted(list[api.value(0)].name);
          return {
            type: 'group',
            children: [
              { type: 'rect', shape: { x: start, y: y - 6, width: Math.max(8, end - start), height: 12, r: 6 }, style: { fill: highlighted ? theme.brand : theme.chartNeutral2 } },
              { type: 'circle', shape: { cx: start, cy: y, r: 4 }, style: { fill: theme.surface, stroke: highlighted ? theme.brand : theme.chartNeutral3, lineWidth: 2 } }
            ]
          };
        },
        data: list.map((c, idx) => ({ name: c.name, value: [idx, c.entryMed, c.entryMed + c.durMed] })),
        markLine: {
          silent: true,
          symbol: 'none',
          lineStyle: { color: theme.alert, type: 'dashed' },
          label: { formatter: `Mediana CADE (${overallEntryMedian}d)`, fontSize: 10, color: theme.alertStrong },
          data: [{ xAxis: overallEntryMedian }]
        }
      }]
    };
  }

  const ordered = [...ganttCases].reverse();
  return {
    textStyle: baseTextStyle(theme),
    tooltip: baseTooltip(theme, {
      formatter: p => `<strong>${p.name}</strong><br/>Entrada: dia ${p.value[1]} · Último ato: dia ${p.value[2]}`
    }),
    grid: { left: 198, right: 24, top: 16, bottom: 32 },
    xAxis: valueAxis(theme, { name: 'Dias desde autuação', nameLocation: 'middle', nameGap: 22 }),
    yAxis: horizontalCategoryAxis(theme, ordered.map(g => g.label), { fontSize: 10 }),
    series: [{
      type: 'custom',
      renderItem: (params, api) => {
        const y = api.coord([0, api.value(0)])[1];
        const x1 = api.coord([api.value(1), api.value(0)])[0];
        const x2 = api.coord([api.value(2), api.value(0)])[0];
        const highlighted = isHighlighted(ordered[api.value(0)].consultancy);
        return {
          type: 'rect',
          shape: { x: x1, y: y - 7, width: Math.max(8, x2 - x1), height: 14, r: 4 },
          style: { fill: highlighted ? theme.brand : theme.chartNeutral2 }
        };
      },
      data: ordered.map((g, idx) => ({ name: g.label, value: [idx, g.startDay, g.endDay] }))
    }]
  };
}

export function buildFirmPortfolioChart({ mode, firms, firmEvolution, hasHighlight }, theme) {
  if (mode === 'quadrant') {
    const visibleFirms = [...firms].sort((a, b) => b.portfolio - a.portfolio).slice(0, 22);
    return {
      textStyle: baseTextStyle(theme),
      tooltip: baseTooltip(theme, {
        formatter: p => {
          const d = p.data.raw;
          return `<strong>${d.firm}</strong><br/>Carteira: ${d.portfolio} proc.<br/>Propensão: ${d.propensity}%<br/>Presença destaque: ${d.highlightCases} de ${d.withEcon}`;
        }
      }),
      grid: { left: 48, right: 28, top: 24, bottom: 42 },
      xAxis: valueAxis(theme, { name: 'Carteira de processos no CADE', nameLocation: 'middle', nameGap: 26 }),
      yAxis: valueAxis(theme, { name: 'Propensão (%)', axisLabel: { formatter: '{value}%', color: theme.chartAxis, fontSize: 10 } }),
      series: [{
        type: 'scatter',
        symbolSize: (val, p) => Math.max(12, Math.min(34, Math.sqrt(p.data.raw.withEcon || 1) * 4.5)),
        label: { show: true, position: 'top', formatter: p => p.data.name, fontSize: 10, color: theme.ink, fontWeight: 500 },
        markLine: {
          silent: true,
          symbol: 'none',
          lineStyle: { color: theme.chartNeutral1, type: 'dashed' },
          data: [{ xAxis: 300 }, { yAxis: 8 }]
        },
        data: visibleFirms.map(f => {
          const penetration = f.highlightCases / Math.max(1, f.withEcon);
          const isOpportunity = penetration < 0.4 && (f.propensity >= 8 || f.portfolio >= 300);
          const color = !hasHighlight
            ? theme.chartNeutral3
            : isOpportunity
              ? theme.alert
              : penetration >= 0.45
                ? theme.brand
                : theme.chartNeutral2;
          return {
            name: f.firm,
            value: [f.portfolio, f.propensity],
            raw: f,
            itemStyle: { color, opacity: 0.88, borderColor: theme.surface, borderWidth: 1.5 }
          };
        })
      }]
    };
  }

  const linePalette = [theme.brand, theme.chartNeutral3, theme.alert, theme.chartNeutral2, theme.chartNeutral1];
  return {
    textStyle: baseTextStyle(theme),
    tooltip: baseTooltip(theme, { trigger: 'axis' }),
    legend: { type: 'scroll', top: 0, textStyle: { fontSize: 10, color: theme.chartAxis } },
    grid: { left: 42, right: 20, top: 30, bottom: 52 },
    xAxis: categoryAxis(theme, firmEvolution.years),
    yAxis: valueAxis(theme),
    dataZoom: buildTimeRangeZoom(0, theme),
    series: firmEvolution.series.map((s, idx) => ({
      name: s.name,
      type: 'line',
      smooth: true,
      itemStyle: { color: linePalette[idx % linePalette.length] },
      data: s.data
    }))
  };
}

export function buildSectorActivityChart({ sectors, highlightLabel, hasHighlight }, theme) {
  const ordered = [...sectors].reverse();
  const maxTotal = Math.max(1, ...ordered.map(s => s.total));
  const maxHighlight = Math.max(1, ...ordered.map(s => s.highlightCount));
  const visualScale = Math.max(1, Math.min(18, (maxTotal * 0.42) / maxHighlight));

  return {
    textStyle: baseTextStyle(theme),
    tooltip: baseTooltip(theme, {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      formatter: params => {
        const sec = ordered[params[0]?.dataIndex ?? 0];
        return `<strong>${sec.name}</strong><br/>Total no setor: ${sec.total.toLocaleString('pt-BR')}<br/>Presença ${highlightLabel}: ${sec.highlightCount}`;
      }
    }),
    grid: { left: 162, right: 20, top: 8, bottom: 22 },
    xAxis: valueAxis(theme),
    yAxis: horizontalCategoryAxis(
      theme,
      ordered.map(s => (s.name.length > 26 ? `${s.name.slice(0, 24)}…` : s.name)),
      { fontWeight: 500 }
    ),
    series: [
      {
        name: 'Total no Setor',
        type: 'bar',
        barWidth: 16,
        itemStyle: { color: theme.chartNeutral1, borderRadius: [0, 4, 4, 0] },
        data: ordered.map(s => ({ value: s.total, name: s.name }))
      },
      {
        name: `Atuação ${highlightLabel}`,
        type: 'bar',
        barGap: '-100%',
        barWidth: 16,
        itemStyle: { color: hasHighlight ? theme.brand : theme.chartNeutral2, borderRadius: [0, 4, 4, 0] },
        data: ordered.map(s => ({ value: Math.round(s.highlightCount * visualScale), name: s.name }))
      }
    ]
  };
}

export function buildTransactionTypesChart({ years, categories }, theme) {
  const fills = [theme.chartNeutral1, theme.chartNeutral2, theme.chartNeutral3, theme.brand];
  return {
    textStyle: baseTextStyle(theme),
    tooltip: baseTooltip(theme, { trigger: 'axis' }),
    legend: { type: 'scroll', bottom: 0, textStyle: { fontSize: 10, color: theme.chartAxis } },
    grid: { left: 38, right: 16, top: 16, bottom: 62 },
    xAxis: categoryAxis(theme, years, { boundaryGap: false }),
    yAxis: valueAxis(theme, { max: 100, axisLabel: { formatter: '{value}%', fontSize: 10, color: theme.chartAxis } }),
    series: categories.map((cat, idx) => ({
      name: cat.name,
      type: 'line',
      stack: 'tot',
      areaStyle: { opacity: idx === 3 ? 0.9 : 0.84 },
      symbol: 'none',
      itemStyle: { color: fills[idx % fills.length] },
      data: cat.data
    }))
  };
}

export function buildReviewDurationChart({ boxplotRows, highlightLabel, hasHighlight }, theme) {
  return {
    textStyle: baseTextStyle(theme),
    tooltip: baseTooltip(theme, { trigger: 'item' }),
    grid: { left: 118, right: 24, top: 16, bottom: 28 },
    xAxis: valueAxis(theme, { name: 'Dias' }),
    yAxis: horizontalCategoryAxis(theme, boxplotRows.map(r => r.label), { fontWeight: 500 }),
    series: [
      {
        name: 'Dispersão (P25–P75)',
        type: 'boxplot',
        itemStyle: { color: theme.brandSoft, borderColor: theme.chartNeutral3, borderWidth: 1.5 },
        data: boxplotRows.map(r => r.stats)
      },
      {
        name: 'Prazo Legal',
        type: 'scatter',
        symbol: 'rect',
        symbolSize: [3, 18],
        itemStyle: { color: theme.alert },
        data: boxplotRows.map((r, idx) => [r.legal, idx])
      },
      {
        name: `Mediana ${highlightLabel}`,
        type: 'scatter',
        symbol: 'diamond',
        symbolSize: 10,
        itemStyle: { color: hasHighlight ? theme.brand : theme.chartNeutral3 },
        data: boxplotRows
          .map((r, idx) => (r.highlightMedian != null ? [r.highlightMedian, idx] : null))
          .filter(Boolean)
      }
    ]
  };
}

export function buildDurationFactorsChart({ factors }, theme) {
  const maxVal = Math.max(520, ...factors.map(f => Math.ceil((f.com || 0) * 1.18)));
  return {
    textStyle: baseTextStyle(theme),
    tooltip: baseTooltip(theme, {
      formatter: p => {
        const item = factors[p.value[0]];
        return `<strong>${item.name}</strong><br/>Sem fator: ${item.sem}d<br/>Com fator: ${item.com}d (${item.diff})`;
      }
    }),
    grid: { left: 105, right: 66, top: 24, bottom: 32 },
    xAxis: valueAxis(theme, { max: maxVal }),
    yAxis: horizontalCategoryAxis(theme, factors.map(i => i.name), { fontWeight: 600 }),
    series: [{
      type: 'custom',
      renderItem: (params, api) => {
        const y = api.coord([0, api.value(0)])[1];
        const x1 = api.coord([api.value(1), api.value(0)])[0];
        const x2 = api.coord([api.value(2), api.value(0)])[0];
        return {
          type: 'group',
          children: [
            { type: 'line', shape: { x1, y1: y, x2, y2: y }, style: { stroke: theme.chartNeutral1, lineWidth: 3 } },
            { type: 'circle', shape: { cx: x1, cy: y, r: 6 }, style: { fill: theme.chartNeutral2 } },
            { type: 'circle', shape: { cx: x2, cy: y, r: 7 }, style: { fill: theme.brand } },
            { type: 'text', style: { text: factors[api.value(0)].diff, x: x2 + 12, y: y + 4, fill: theme.alertStrong, fontSize: 11, fontWeight: 700 } }
          ]
        };
      },
      data: factors.map((i, idx) => [idx, i.sem, i.com])
    }]
  };
}

export function buildSectorDurationChart({ sectors, hasHighlight }, theme) {
  const ordered = [...sectors].reverse();
  return {
    textStyle: baseTextStyle(theme),
    tooltip: baseTooltip(theme, {
      formatter: p => {
        const d = ordered[p.dataIndex];
        return `<strong>${d.fullName || d.name}</strong><br/>Média: ${d.dias} dias<br/>Volume: ${d.vol} ACs ord.`;
      }
    }),
    grid: { left: 150, right: 24, top: 12, bottom: 26 },
    xAxis: valueAxis(theme),
    yAxis: horizontalCategoryAxis(theme, ordered.map(d => d.name)),
    series: [
      { type: 'bar', barWidth: 2, itemStyle: { color: theme.chartNeutral1 }, data: ordered.map(d => d.dias) },
      {
        type: 'scatter',
        symbolSize: (val, p) => Math.max(10, Math.min(24, Math.sqrt(ordered[p.dataIndex]?.vol || 4) * 2.5)),
        data: ordered.map(d => ({
          value: d.dias,
          itemStyle: {
            color: d.hasHighlight && hasHighlight ? theme.brand : theme.surface,
            borderColor: theme.brand,
            borderWidth: 2
          }
        }))
      }
    ]
  };
}

export function buildComplexCasesChart({ years, complexSeries, deeSeries }, theme) {
  return {
    textStyle: baseTextStyle(theme),
    tooltip: baseTooltip(theme, { trigger: 'axis', axisPointer: { type: 'shadow' } }),
    legend: { type: 'scroll', top: 0, textStyle: { fontSize: 10, color: theme.chartAxis } },
    grid: { left: 36, right: 16, top: 28, bottom: 52 },
    xAxis: categoryAxis(theme, years),
    yAxis: valueAxis(theme),
    dataZoom: buildTimeRangeZoom(0, theme),
    series: [
      { name: 'ACs Complexos', type: 'bar', itemStyle: { color: theme.chartNeutral1, borderRadius: [3, 3, 0, 0] }, data: complexSeries },
      { name: 'Peças do DEE', type: 'bar', itemStyle: { color: theme.brand, borderRadius: [3, 3, 0, 0] }, data: deeSeries }
    ]
  };
}

export function buildMonthlyMeetingsChart({ months, highlightCounts, otherCounts, highlightLabel }, theme) {
  return {
    textStyle: baseTextStyle(theme),
    tooltip: baseTooltip(theme, { trigger: 'axis', axisPointer: { type: 'cross' } }),
    legend: { type: 'scroll', top: 0, textStyle: { fontSize: 10, color: theme.chartAxis } },
    grid: { left: 36, right: 16, top: 28, bottom: 52 },
    xAxis: categoryAxis(theme, months),
    yAxis: valueAxis(theme),
    dataZoom: buildTimeRangeZoom(35, theme),
    series: [
      { name: highlightLabel || 'Destaque', type: 'bar', stack: 'r', itemStyle: { color: theme.brand }, data: highlightCounts },
      { name: 'Demais atores', type: 'bar', stack: 'r', itemStyle: { color: theme.chartNeutral1, borderRadius: [2, 2, 0, 0] }, data: otherCounts }
    ]
  };
}

export function buildMeetingParticipantsChart({ items, isHighlighted }, theme) {
  const ordered = [...items].reverse();
  return {
    textStyle: baseTextStyle(theme),
    tooltip: baseTooltip(theme, { trigger: 'axis' }),
    grid: { left: 118, right: 32, top: 10, bottom: 24 },
    xAxis: valueAxis(theme),
    yAxis: horizontalCategoryAxis(theme, ordered.map(i => i.shortName || i.name), { fontWeight: 500 }),
    series: [
      { type: 'bar', barWidth: 2, itemStyle: { color: theme.chartNeutral1 }, data: ordered.map(i => i.value) },
      {
        type: 'scatter',
        symbolSize: 10,
        label: { show: true, position: 'right', fontSize: 10, color: theme.inkMuted },
        data: ordered.map(i => ({
          value: i.value,
          itemStyle: { color: isHighlighted(i.name) ? theme.brand : theme.chartNeutral3 }
        }))
      }
    ]
  };
}
