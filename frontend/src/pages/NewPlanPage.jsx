import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import StepSchoolMajor from '../components/steps/StepSchoolMajor'
import StepUploadTranscript from '../components/steps/StepUploadTranscript'
import StepTranscript from '../components/steps/StepTranscript'
import StepSchedule from '../components/steps/StepSchedule'

const STEPS = ['School & Major', 'Upload Transcript', 'Your Transcript', 'Schedule']

export default function NewPlanPage() {
  const [step, setStep] = useState(0)
  const [planData, setPlanData] = useState({
    school: '',
    majors: [],
    unitsPerSemester: 16,
  })
  const [transcript, setTranscript] = useState(null)
  const [schedule, setSchedule] = useState(null)
  const navigate = useNavigate()

  const next = () => setStep((s) => Math.min(s + 1, STEPS.length - 1))
  const back = () => {
    if (step === 0) navigate('/')
    else setStep((s) => s - 1)
  }

  return (
    <div className="min-h-screen bg-neutral-950 flex flex-col">
      {/* Progress indicator */}
      <div className="flex items-center justify-center gap-2 pt-8 pb-4">
        {STEPS.map((label, i) => (
          <div key={label} className="flex items-center gap-2">
            <div
              className={`w-2.5 h-2.5 rounded-full transition-colors ${
                i === step
                  ? 'bg-blue-500'
                  : i < step
                  ? 'bg-blue-800'
                  : 'bg-neutral-700'
              }`}
            />
            {i < STEPS.length - 1 && (
              <div
                className={`w-8 h-px ${
                  i < step ? 'bg-blue-800' : 'bg-neutral-700'
                }`}
              />
            )}
          </div>
        ))}
      </div>

      <main className="flex-1 flex items-center justify-center px-4 py-8">
        {step === 0 && (
          <StepSchoolMajor
            planData={planData}
            setPlanData={setPlanData}
            onNext={next}
            onBack={back}
          />
        )}
        {step === 1 && (
          <StepUploadTranscript
            planData={planData}
            onNext={(parsedTranscript) => {
              setTranscript(parsedTranscript)
              next()
            }}
            onBack={back}
          />
        )}
        {step === 2 && (
          <StepTranscript
            transcript={transcript}
            setTranscript={setTranscript}
            onNext={next}
            onBack={back}
          />
        )}
        {step === 3 && (
          <StepSchedule
            planData={planData}
            transcript={transcript}
            schedule={schedule}
            setSchedule={setSchedule}
            onBack={back}
          />
        )}
      </main>
    </div>
  )
}
