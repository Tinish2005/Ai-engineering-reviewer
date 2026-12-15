import ScoreCard from "../components/ScoreCard";
import MetricCard from "../components/MetricCard";
import ComplexityCard from "../components/ComplexityCard";
import FindingList from "../components/FindingList";
import RuleCheckCard from "../components/RuleCheckCard";
import AISummary from "../components/AISummary";

// Maps backend A2UI component types to React components.
export const componentRegistry = {
  score_card: ScoreCard,
  metric_card: MetricCard,
  complexity_card: ComplexityCard,
  finding_list: FindingList,
  rule_check_card: RuleCheckCard,
  ai_summary: AISummary,
};
