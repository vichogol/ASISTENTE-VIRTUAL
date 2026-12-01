import type { ChatResponse, Suggestion } from './api.ts';

export type Turn = { question: string; data?: ChatResponse; error?: string; helpful?: boolean };

export const WELCOME = {
  title: '¡Hola! Soy Peñalolín. ¿En qué te puedo ayudar?',
  text: 'Escribe tu pregunta o elige uno de los temas de abajo para empezar.',
};
export const OIRS_PHONE = { label: '+56 2 2486 8000', url: 'tel:+56224868000' };

export function downloadConversation(turns: Turn[], topics: Suggestion[]) {
  const exportedAt = new Date().toISOString();
  const conversation = {
    schema_version: 1,
    assistant: 'Peñalolín',
    exported_at: exportedAt,
    welcome: { ...WELCOME, suggestions: topics.map(({ label, question }) => ({ label, question })) },
    turns: turns.map(({ question, data, error, helpful }) => {
      if (data) {
        const { interaction_id: interactionId, ...response } = data;
        return {
          question,
          status: 'answered',
          response,
          ...(interactionId && { feedback: { helpful: helpful ?? null } }),
        };
      }
      if (error) return { question, status: 'error', error: { message: error, contact: OIRS_PHONE } };
      return { question, status: 'pending' };
    }),
  };
  const blob = new Blob([JSON.stringify(conversation, null, 2) + '\n'], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = 'penalolin-' + exportedAt.replaceAll(':', '-') + '.json';
  document.body.append(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}
