interface FuturePredictionsTypes {
  date: string;
  predicted_score: number;
}

/** The back end sends an error in place of the list when there are too few matches. */
export interface PredictionsData {
  future_predictions: FuturePredictionsTypes[] | { error: string } | null;
}
