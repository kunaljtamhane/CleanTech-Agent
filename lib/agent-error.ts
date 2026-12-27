// Older backend deployments returned provider exceptions as blocked answers.
export function displayAnswer(answer: string, blocked: boolean): string {
  if (!blocked || !answer.startsWith("Error: agent failed to process query")) return answer;
  if (/credit_balance_exhausted|insufficient_quota|no credits remaining/i.test(answer)) {
    return "CleanTech Desk is out of API credits. Your question is saved. Please resend it once the service is restored.";
  }
  return "CleanTech Desk could not process this question. Your question is saved. Please try again later.";
}
