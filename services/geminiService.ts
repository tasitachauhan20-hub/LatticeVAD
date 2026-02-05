
import { DetectionRequest, DetectionResponse, Classification } from "../types";

async function analyzeVoice(request: DetectionRequest, apiKey?: string): Promise<DetectionResponse> {
  try {
    const res = await fetch('/api/voice-detection', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'x-api-key': apiKey || ''
      },
      body: JSON.stringify(request)
    });

    const data = await res.json();

    if (!res.ok || data.status === 'error') {
      return {
        status: 'error',
        language: request.language,
        classification: Classification.HUMAN,
        confidenceScore: 0,
        explanation: data.message || 'Remote analysis failed',
        message: data.message
      } as any;
    }

    // Normalize/validate the response shape
    return {
      status: data.status === 'success' ? 'success' : 'error',
      language: request.language,
      classification: data.classification as Classification,
      confidenceScore: Number(data.confidenceScore) || 0,
      explanation: data.explanation || ''
    } as DetectionResponse;
  } catch (err: any) {
    console.error('Remote analysis error:', err);
    return {
      status: 'error',
      language: request.language,
      classification: Classification.HUMAN,
      confidenceScore: 0,
      explanation: err.message || 'Network or processing error'
    } as any;
  }
}

export const geminiService = { analyzeVoice };
