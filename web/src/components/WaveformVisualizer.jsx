import React from 'react'
import { motion } from 'framer-motion'

const BASE_HEIGHTS = [10, 18, 28, 16, 36, 46, 24, 42, 32, 20, 38, 28, 16, 26, 12]

export default function WaveformVisualizer({ active = false, listening = false }) {
  return (
    <div className="flex items-center justify-center gap-[4px] h-12 px-2">
      {BASE_HEIGHTS.map((h, i) => {
        const isHot = active || listening
        return (
          <motion.span
            key={i}
            className="w-[3.5px] rounded-full"
            style={{
              background: listening
                ? 'linear-gradient(180deg, #E11D48 0%, #FB7185 100%)'
                : active
                  ? 'linear-gradient(180deg, #4F46E5 0%, #818CF8 100%)'
                  : 'linear-gradient(180deg, #6366F1 0%, #A5B4FC 100%)',
            }}
            animate={
              isHot
                ? {
                    height: [
                      Math.max(8, h * 0.4),
                      Math.min(48, h * 1.15),
                      Math.max(10, h * 0.55),
                      Math.min(46, h * 1.05),
                    ],
                    opacity: [0.65, 1, 0.75, 1],
                  }
                : {
                    height: [h * 0.45, h * 0.65, h * 0.45],
                    opacity: [0.45, 0.75, 0.45],
                  }
            }
            transition={{
              duration: isHot ? 0.65 + (i % 4) * 0.14 : 2.2 + (i % 5) * 0.25,
              repeat: Infinity,
              repeatType: 'mirror',
              ease: 'easeInOut',
              delay: i * 0.05,
            }}
          />
        )
      })}
    </div>
  )
}
