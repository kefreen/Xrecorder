'use client';

import React, { useEffect, useRef } from 'react';
import * as d3 from 'd3';
import cloud from 'd3-cloud';

interface WordCloudProps {
  words: { text: string; value: number; size?: number }[];
  width?: number;
  height?: number;
}

export function WordCloud({ words, width = 600, height = 400 }: WordCloudProps) {
  const svgRef = useRef<SVGSVGElement>(null);

  useEffect(() => {
    if (!svgRef.current || !words.length) return;

    // Clear previous content
    d3.select(svgRef.current).selectAll('*').remove();

    // Calculate font sizes
    const maxValue = Math.max(...words.map((w) => w.value));
    const minValue = Math.min(...words.map((w) => w.value));
    const fontScale = d3
      .scaleLinear()
      .domain([minValue, maxValue])
      .range([12, 60]);

    // Color scale
    const colorScale = d3.scaleOrdinal(d3.schemeCategory10);

    // Create word cloud layout
    const layout = cloud()
      .size([width, height])
      .words(
        words.map((w) => ({
          text: w.text,
          size: fontScale(w.value),
          value: w.value,
        }))
      )
      .padding(5)
      .rotate(() => (Math.random() > 0.5 ? 0 : 90))
      .fontSize((d: any) => d.size)
      .on('end', draw);

    layout.start();

    function draw(words: any[]) {
      const svg = d3
        .select(svgRef.current)
        .attr('width', width)
        .attr('height', height);

      const g = svg
        .append('g')
        .attr('transform', `translate(${width / 2},${height / 2})`);

      g.selectAll('text')
        .data(words)
        .enter()
        .append('text')
        .style('font-size', (d: any) => `${d.size}px`)
        .style('font-family', 'Inter, sans-serif')
        .style('font-weight', '500')
        .style('fill', (_, i) => colorScale(String(i)))
        .attr('text-anchor', 'middle')
        .attr('transform', (d: any) => `translate(${d.x},${d.y}) rotate(${d.rotate})`)
        .text((d: any) => d.text)
        .style('cursor', 'pointer')
        .style('opacity', 0)
        .transition()
        .duration(500)
        .delay((_, i) => i * 20)
        .style('opacity', 1);
    }
  }, [words, width, height]);

  if (!words.length) {
    return (
      <div className="flex items-center justify-center h-64 bg-slate-50 rounded-lg">
        <p className="text-slate-500">No word data available</p>
      </div>
    );
  }

  return (
    <div className="flex justify-center">
      <svg ref={svgRef} className="overflow-visible" />
    </div>
  );
}
