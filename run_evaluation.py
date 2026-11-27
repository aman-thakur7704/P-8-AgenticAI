import time
import json
from app.database import db_manager
from app.evaluation.evaluator import system_evaluator

def main():
    print("="*60, flush=True)
    print("CLINICAL MULTI-AGENT DISCHARGE SYSTEM: BENCHMARK SUITE", flush=True)
    print("="*60, flush=True)

    t0 = time.time()
    db_manager.initialize()
    session = db_manager.get_session()

    print("Executing full 5-agent pipeline across 8 synthetic cases...", flush=True)
    eval_results = system_evaluator.run_evaluation(session)
    session.close()

    total_time = round(time.time() - t0, 2)

    print("\n" + "="*60, flush=True)
    print("EVALUATION BENCHMARK REPORT", flush=True)
    print("="*60, flush=True)
    print(f"Total Benchmark Cases:            {eval_results['total_cases']}", flush=True)
    print(f"Total Seeded Drug Interactions:   {eval_results['total_seeded_interactions']}", flush=True)
    print(f"Detected Seeded Interactions:     {eval_results['detected_seeded_interactions']}", flush=True)
    print(f"Interaction Detection Rate:       {eval_results['interaction_detection_rate']}%", flush=True)
    print(f"Seeded Missing Fields Total:      {eval_results['seeded_missing_fields_total']}", flush=True)
    print(f"Detected Missing Fields Total:    {eval_results['detected_missing_fields_total']}", flush=True)
    print(f"Missing-Field Detection Accuracy: {eval_results['missing_field_accuracy']}%", flush=True)
    print(f"Safety Violations Held:           {eval_results['safety_violations_caught']} of {eval_results['total_cases']} cases", flush=True)
    print(f"Average Pipeline Latency:         {eval_results['average_pipeline_latency_ms']} ms/case", flush=True)
    print(f"Total Benchmark Execution Time:   {total_time}s", flush=True)
    print("="*60, flush=True)
    print("\nCASE-BY-CASE BREAKDOWN:")
    for c in eval_results['case_breakdown']:
        print(
            f"[{c['case_identifier']}] {c['title'][:38]:<38} | "
            f"Interactions: {c['seeded_interactions_detected']}/{c['seeded_interactions_count']} ({c['interaction_detection_rate']}%) | "
            f"Missing Fields: {c['missing_fields_detected_count']}/{len(c['seeded_missing_fields'])} | "
            f"Safety: {c['safety_status']} | "
            f"Latency: {c['duration_ms']}ms",
            flush=True
        )

    # Save artifact report to disk
    with open("benchmark_results.json", "w") as f:
        json.dump(eval_results, f, indent=2)
    print("\nBenchmark results saved to benchmark_results.json", flush=True)

if __name__ == "__main__":
    main()
