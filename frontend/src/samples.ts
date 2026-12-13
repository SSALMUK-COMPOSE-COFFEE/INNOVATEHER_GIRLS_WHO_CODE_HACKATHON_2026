import { sanitizeExtract } from "./api";
import type { ExtractResponse } from "./types";

export const SAMPLE_ACCOUNT = "devon.demo";

interface SampleRecord {
  file: string;
  reference_date: string | null;
  result: ExtractResponse;
}

export interface LoadedSample {
  file: File;
  referenceDate: string;
  result: ExtractResponse;
}

export async function loadSamples(): Promise<LoadedSample[]> {
  const response = await fetch("/samples/samples.json");
  if (!response.ok) throw new Error("samples unavailable");
  const records = (await response.json()) as SampleRecord[];
  return Promise.all(
    records.map(async (record) => {
      const image = await fetch(`/samples/${record.file}`);
      if (!image.ok) throw new Error("sample image unavailable");
      const file = new File([await image.blob()], record.file, { type: "image/png" });
      return { file, referenceDate: record.reference_date ?? "", result: sanitizeExtract(record.result) };
    }),
  );
}
