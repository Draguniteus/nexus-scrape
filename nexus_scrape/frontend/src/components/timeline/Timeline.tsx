import { useEffect, useRef } from 'react';
import * as d3 from 'd3';
import type { TimelineEntry } from '@/types/nexus';

interface TimelineProps {
  entries: TimelineEntry[];
  height?: number;
}

export function Timeline({ entries, height = 300 }: TimelineProps) {
  const svgRef = useRef<SVGSVGElement>(null);

  useEffect(() => {
    if (!svgRef.current || entries.length === 0) return;

    const svg = d3.select(svgRef.current);
    svg.selectAll('*').remove();

    const margin = { top: 20, right: 30, bottom: 40, left: 60 };
    const width = (svgRef.current.parentElement?.clientWidth ?? 600) - margin.left - margin.right;
    const innerHeight = height - margin.top - margin.bottom;

    const g = svg
      .attr('width', width + margin.left + margin.right)
      .attr('height', height)
      .append('g')
      .attr('transform', `translate(${margin.left},${margin.top})`);

    // Parse dates
    const parseDate = (d: string | undefined) => d ? new Date(d) : null;
    const validEntries = entries
      .map((e) => ({ ...e, date: parseDate(e.start_date) }))
      .filter((e) => e.date != null) as (TimelineEntry & { date: Date })[];

    if (validEntries.length === 0) return;

    validEntries.sort((a, b) => a.date.getTime() - b.date.getTime());

    const xScale = d3.scaleTime()
      .domain(d3.extent(validEntries, (d) => d.date) as [Date, Date])
      .range([0, width]);

    const yScale = d3.scaleBand()
      .domain(validEntries.map((_, i) => String(i)))
      .range([0, innerHeight])
      .padding(0.4);

    // Axes
    g.append('g')
      .attr('transform', `translate(0,${innerHeight})`)
      .call(d3.axisBottom(xScale).ticks(5).tickFormat(d3.timeFormat('%Y-%m-%d') as (domainValue: Date | d3.NumberValue, index: number) => string))
      .selectAll('text')
      .attr('fill', '#94a3b8')
      .attr('font-size', '10px');

    g.selectAll('.domain, .tick line').attr('stroke', '#334155');

    // Lines
    validEntries.forEach((entry, i) => {
      const y = (yScale(String(i)) ?? 0) + (yScale.bandwidth() ?? 0) / 2;
      const x = xScale(entry.date);

      // Vertical line
      g.append('line')
        .attr('x1', x)
        .attr('x2', x)
        .attr('y1', y)
        .attr('y2', innerHeight)
        .attr('stroke', '#334155')
        .attr('stroke-width', 1)
        .attr('stroke-dasharray', '3,3');

      // Dot
      g.append('circle')
        .attr('cx', x)
        .attr('cy', y)
        .attr('r', 4)
        .attr('fill', entry.strength >= 0.7 ? '#ef4444' : entry.strength >= 0.4 ? '#f97316' : '#22c55e')
        .attr('stroke', '#0b1120')
        .attr('stroke-width', 1.5);

      // Label
      g.append('text')
        .attr('x', x + 6)
        .attr('y', y - 4)
        .attr('fill', '#cbd5e1')
        .attr('font-size', '10px')
        .text(entry.entity.length > 20 ? entry.entity.slice(0, 18) + '…' : entry.entity);

      g.append('text')
        .attr('x', x + 6)
        .attr('y', y + 12)
        .attr('fill', '#64748b')
        .attr('font-size', '9px')
        .text(entry.relationship);
    });
  }, [entries, height]);

  if (entries.length === 0) {
    return (
      <div className="flex items-center justify-center h-full text-slate-500 text-sm">
        No timeline data available
      </div>
    );
  }

  return (
    <div className="bg-slate-900 rounded-lg border border-slate-700 p-2 overflow-x-auto">
      <svg ref={svgRef} />
    </div>
  );
}
