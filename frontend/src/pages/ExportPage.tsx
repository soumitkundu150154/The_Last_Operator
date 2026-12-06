import React, { useState } from 'react';
import {
  AlertCircle,
  Archive,
  CheckCircle2,
  Download,
  FileJson,
  FileSpreadsheet,
  Image as ImageIcon,
  Loader2,
} from 'lucide-react';
import { api } from '../services/api';
import type { DashboardStats } from '../types/benchmark';
import { StatusBadge } from '../components/StatusBadge';

export const ExportPage: React.FC<{ stats: DashboardStats | null }> = ({ stats }) => {
  const [onlyValid, setOnlyValid] = useState<boolean>(true);
  const [downloadingKey, setDownloadingKey] = useState<string | null>(null);
  const [successMsg, setSuccessMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const handleDownload = async (key: string, url: string, filename: string) => {
    setDownloadingKey(key);
    setSuccessMsg(null);
    setErrorMsg(null);
    try {
      const response = await fetch(url);
      if (!response.ok) {
        let detail = `HTTP ${response.status}`;
        try {
          const body = await response.json();
          detail = body.detail || detail;
        } catch {
          // ignore non-json body
        }
        throw new Error(detail);
      }

      const blob = await response.blob();
      if (blob.size === 0) {
        throw new Error(`Export returned an empty file for ${filename}.`);
      }

      const objectUrl = URL.createObjectURL(blob);
      const anchor = document.createElement('a');
      anchor.href = objectUrl;
      anchor.download = filename;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(objectUrl);

      const sizeKb = (blob.size / 1024).toFixed(1);
      setSuccessMsg(`Downloaded ${filename} (${sizeKb} KB).`);
    } catch (err) {
      setErrorMsg(
        err instanceof Error ? `Export failed: ${err.message}` : `Failed to export ${filename}.`
      );
    } finally {
      setDownloadingKey(null);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-graphite-100">
          Export Dataset
        </h1>
        <p className="text-sm text-graphite-400 mt-0.5">
          Download reproducible benchmark artifacts in JSON, flat CSV task format, or a complete ZIP archive with synthetic images.
        </p>
      </div>

      <div className="bg-graphite-900 border border-graphite-700 rounded p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <div className="text-sm font-medium text-graphite-100">
            Validation Filter Policy
          </div>
          <div className="text-xs text-graphite-400 mt-0.5">
            By default, invalid scenarios are excluded from benchmark exports.
          </div>
        </div>
        <label className="inline-flex items-center gap-2.5 text-xs font-mono text-graphite-200 cursor-pointer">
          <input
            type="checkbox"
            checked={onlyValid}
            onChange={(e) => setOnlyValid(e.target.checked)}
            className="accent-amber-500"
          />
          <span>Export Validated Scenarios Only ({stats?.validated_scenarios ?? 0})</span>
        </label>
      </div>

      {successMsg && (
        <div className="p-3.5 bg-emerald-muted/15 border border-emerald-muted/40 rounded text-xs font-mono text-emerald-soft flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4 shrink-0" />
          <span>{successMsg}</span>
        </div>
      )}

      {errorMsg && (
        <div className="p-3.5 bg-crimson-muted/20 border border-crimson-muted/50 rounded text-xs font-mono text-crimson-soft flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          <span>{errorMsg}</span>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-5">
        <div className="bg-graphite-900 border border-graphite-700 rounded p-5 flex flex-col justify-between space-y-4">
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <FileJson className="w-6 h-6 text-amber-400" />
              <StatusBadge label="JSON" tone="amber" />
            </div>
            <h2 className="text-base font-semibold text-graphite-100">
              Benchmark Metadata & Ground Truth
            </h2>
            <p className="text-xs text-graphite-400 leading-relaxed">
              Full structured dataset with machine configurations, telemetry readings, visual references, tasks, and deterministic reasoning chains.
            </p>
          </div>
          <button
            type="button"
            disabled={downloadingKey !== null}
            onClick={() =>
              handleDownload(
                'json',
                api.getExportJsonUrl(onlyValid),
                'the_last_operator_benchmark.json'
              )
            }
            className="inline-flex items-center justify-center gap-2 px-4 py-2 bg-graphite-800 hover:bg-graphite-700 disabled:opacity-50 border border-graphite-600 rounded text-xs font-mono text-graphite-100"
          >
            {downloadingKey === 'json' ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin text-amber-400" />
            ) : (
              <Download className="w-3.5 h-3.5 text-amber-400" />
            )}
            {downloadingKey === 'json' ? 'Exporting JSON...' : 'Download JSON'}
          </button>
        </div>

        <div className="bg-graphite-900 border border-graphite-700 rounded p-5 flex flex-col justify-between space-y-4">
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <FileSpreadsheet className="w-6 h-6 text-emerald-soft" />
              <StatusBadge label="CSV" tone="green" />
            </div>
            <h2 className="text-base font-semibold text-graphite-100">
              Task-Level Evaluation Table
            </h2>
            <p className="text-xs text-graphite-400 leading-relaxed">
              Tabular CSV flattened by reasoning task ID with expected answers, evidence references, and key sensor telemetry columns.
            </p>
          </div>
          <button
            type="button"
            disabled={downloadingKey !== null}
            onClick={() =>
              handleDownload(
                'csv',
                api.getExportCsvUrl(onlyValid),
                'the_last_operator_benchmark.csv'
              )
            }
            className="inline-flex items-center justify-center gap-2 px-4 py-2 bg-graphite-800 hover:bg-graphite-700 disabled:opacity-50 border border-graphite-600 rounded text-xs font-mono text-graphite-100"
          >
            {downloadingKey === 'csv' ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin text-emerald-soft" />
            ) : (
              <Download className="w-3.5 h-3.5 text-emerald-soft" />
            )}
            {downloadingKey === 'csv' ? 'Exporting CSV...' : 'Download CSV'}
          </button>
        </div>

        <div className="bg-graphite-900 border border-graphite-700 rounded p-5 flex flex-col justify-between space-y-4">
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <Archive className="w-6 h-6 text-amber-400" />
              <StatusBadge label="ZIP PACKAGE" tone="amber" />
            </div>
            <h2 className="text-base font-semibold text-graphite-100">
              Complete Benchmark Bundle
            </h2>
            <p className="text-xs text-graphite-400 leading-relaxed">
              Self-contained archive bundling JSON, CSV, and all {stats?.total_visuals ?? 0} generated PNG/SVG synthetic visual evidence files.
            </p>
          </div>
          <button
            type="button"
            disabled={downloadingKey !== null}
            onClick={() =>
              handleDownload(
                'package',
                api.getExportPackageUrl(onlyValid),
                'the_last_operator_package.zip'
              )
            }
            className="inline-flex items-center justify-center gap-2 px-4 py-2 bg-amber-500 hover:bg-amber-400 disabled:opacity-50 text-graphite-950 font-semibold rounded text-xs font-mono"
          >
            {downloadingKey === 'package' ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
            ) : (
              <Download className="w-3.5 h-3.5" />
            )}
            {downloadingKey === 'package' ? 'Building ZIP...' : 'Download ZIP Bundle'}
          </button>
        </div>

        <div className="bg-graphite-900 border border-graphite-700 rounded p-5 flex flex-col justify-between space-y-4">
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <ImageIcon className="w-6 h-6 text-amber-400" />
              <StatusBadge label="IMAGES ZIP" tone="amber" />
            </div>
            <h2 className="text-base font-semibold text-graphite-100">
              Generated Visual Evidence Archive
            </h2>
            <p className="text-xs text-graphite-400 leading-relaxed">
              Download only the {stats?.total_visuals ?? 0} generated PNG and SVG visual evidence assets organized by scenario ID.
            </p>
          </div>
          <button
            type="button"
            disabled={downloadingKey !== null}
            onClick={() =>
              handleDownload(
                'images',
                api.getExportImagesUrl(onlyValid),
                'the_last_operator_images.zip'
              )
            }
            className="inline-flex items-center justify-center gap-2 px-4 py-2 bg-graphite-800 hover:bg-graphite-700 disabled:opacity-50 border border-graphite-600 rounded text-xs font-mono text-graphite-100"
          >
            {downloadingKey === 'images' ? (
              <Loader2 className="w-3.5 h-3.5 animate-spin text-amber-400" />
            ) : (
              <Download className="w-3.5 h-3.5 text-amber-400" />
            )}
            {downloadingKey === 'images' ? 'Packaging Images...' : 'Download Images ZIP'}
          </button>
        </div>

        <div className="bg-graphite-900 border border-graphite-700 rounded p-5 flex flex-col justify-between space-y-4 md:col-span-2 xl:col-span-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="space-y-1">
              <div className="flex items-center gap-2">
                <FileJson className="w-4 h-4 text-emerald-soft" />
                <h2 className="text-sm font-semibold text-graphite-100">
                  Evaluation Results &amp; Failure Analysis Report ({stats?.total_evaluations ?? 0} records)
                </h2>
                <StatusBadge label="EVALUATIONS JSON" tone="green" />
              </div>
              <p className="text-xs text-graphite-400">
                Export all persisted manual and VLM evaluation results, aggregate accuracy metrics, and failure breakdowns.
              </p>
            </div>
            <button
              type="button"
              disabled={downloadingKey !== null}
              onClick={() =>
                handleDownload(
                  'evaluations',
                  api.getExportEvaluationsUrl(),
                  'the_last_operator_evaluations.json'
                )
              }
              className="inline-flex items-center justify-center gap-2 px-4 py-2 bg-graphite-800 hover:bg-graphite-700 disabled:opacity-50 border border-graphite-600 rounded text-xs font-mono text-graphite-100 shrink-0"
            >
              {downloadingKey === 'evaluations' ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin text-emerald-soft" />
              ) : (
                <Download className="w-3.5 h-3.5 text-emerald-soft" />
              )}
              {downloadingKey === 'evaluations' ? 'Exporting Evals...' : 'Download Evaluations JSON'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
