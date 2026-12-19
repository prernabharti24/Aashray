import React from 'react';
import { ArrowLeft, ArrowRight } from 'lucide-react';
import { useShelter } from '../../context/ShelterContext';

interface StageNavBarProps {
  backPage?: string;
  backLabel?: string;
  nextPage?: string;
  nextLabel?: string;
  nextDisabled?: boolean;
  onNext?: () => void;
}

export const StageNavBar: React.FC<StageNavBarProps> = ({
  backPage,
  backLabel = 'Back',
  nextPage,
  nextLabel = 'Continue',
  nextDisabled = false,
  onNext,
}) => {
  const { setActivePage } = useShelter();

  return (
    <div className="bg-white rounded-2xl border border-[#DFDCCE] px-5 py-3.5 flex flex-wrap items-center justify-between gap-3 shadow-xs">
      {backPage ? (
        <button
          type="button"
          onClick={() => setActivePage(backPage)}
          className="px-4 py-2 rounded-xl border border-[#D5D3C5] bg-[#FAF8F2] hover:bg-white text-xs font-bold text-[#064C42] inline-flex items-center space-x-1.5 cursor-pointer"
        >
          <ArrowLeft className="w-3.5 h-3.5" />
          <span>{backLabel}</span>
        </button>
      ) : (
        <div />
      )}

      {(nextPage || onNext) && (
        <button
          type="button"
          disabled={nextDisabled}
          onClick={() => {
            if (onNext) onNext();
            else if (nextPage) setActivePage(nextPage);
          }}
          className="px-5 py-2.5 rounded-xl bg-[#064C42] hover:bg-[#0B6257] disabled:opacity-45 disabled:cursor-not-allowed text-white text-xs font-bold inline-flex items-center space-x-1.5 shadow-xs cursor-pointer"
        >
          <span>{nextLabel}</span>
          <ArrowRight className="w-3.5 h-3.5" />
        </button>
      )}
    </div>
  );
};
