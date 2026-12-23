"use client";

import { Banner } from "@astryxdesign/core/Banner";
import { Heading } from "@astryxdesign/core/Heading";
import { Skeleton } from "@astryxdesign/core/Skeleton";
import { Text } from "@astryxdesign/core/Text";
import { VStack } from "@astryxdesign/core/VStack";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

type Report = { status?: string; note?: string; date?: string; columns?: string[]; rows?: string[][] };

export default function Evaluation() {
  const [report, setReport] = useState<Report | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { api<Report>("/api/evaluation").then(setReport).catch((e) => setError(e.message)); }, []);

  return (
    <div className="page">
      <VStack gap={4}>
        <Heading level={1}>Evaluation</Heading>
        {error && <Banner status="error" title="The results did not load" description={error} />}
        {!report && !error && <Skeleton height={160} />}
        {report && !report.rows && <Text>Not measured yet. Results appear here once the evaluation script has run.</Text>}
        {report?.rows && (
          <VStack gap={3}>
            <div className="measure"><Text>{report.note}</Text></div>
            <div className="scroll-x" tabIndex={0} role="region" aria-label="Results table">
              <table className="compare">
                <thead><tr>{report.columns!.map((c) => <th scope="col" key={c}>{c}</th>)}</tr></thead>
                <tbody>
                  {report.rows.map((row) => (
                    <tr key={row[0]}>{row.map((cell, i) => (i ? <td key={i}>{cell}</td> : <th scope="row" key={i}>{cell}</th>))}</tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Text type="supporting" color="secondary">Measured {report.date}.</Text>
          </VStack>
        )}
      </VStack>
    </div>
  );
}
