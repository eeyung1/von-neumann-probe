# Phase 10 exploratory feasibility correction

Grok verified L(0)=0.95073158 and d_max approximately 0.04003, but subsequently called the region empty using the original d=0.05 baseline. This is inconsistent if d is allowed to decrease.

For expensive transfers all four conditional lower bounds equal L=0.9514851580042597. With t=0.98-q, worst regular double outage z=0.02, and maximum overlap min(d,z), the lower surface is
L * [0.98 + t^2 * ((1-lambda)*0.02*(1-d) + lambda*max(0,0.02-d))].
At d=lambda=q=0 this equals 0.9507315817591203. At lambda=q=0 the d ceiling is 0.04002936522190992. At d=q=0 lambda has no effect. At d=lambda=0 the q ceiling is 0.98-sqrt((0.95/L-0.98)/0.02).

For other scenarios at lambda=q=0 reducing d cannot decrease the lower surface because emergency availability cannot worsen the conditional success probabilities. All four already pass at d=0.05. Hence the origin is feasible for all five under the frozen synthetic model. The full joint region still requires numerical evaluation of every scenario with screen.py. No fresh simulation, hardware mass verification, or physical calibration is claimed. Keep PR draft.
