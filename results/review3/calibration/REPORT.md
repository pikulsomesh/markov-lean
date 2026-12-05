# Simulation check of the fixed-similarity estimators

Inputs: `/mnt/project-files/data/pilot3/judge_labels.parquet`, `/mnt/project-files/data/pilot3/sample_steps.parquet`. 91050 labelled steps of 7781 pilot proofs, 515906 pairs (lag 1-10). Up to 100 replicates per cell, 200 stratified permutations each, seed 0.

## Headline

- No order effect, argmax/noise=0.02 (100 replicates): rho_wp (all three) 0.973 (sd 0.008), rejected at 5% in 74% (permutation); headline cells 0.988 (MH rejects 30%); pooled 1.056 / 1.058; shuffle 0.721.
- No order effect, sampled/noise=0.02 (100 replicates): rho_wp (all three) 0.994 (sd 0.008), rejected at 5% in 14% (permutation); headline cells 0.998 (MH rejects 10%); pooled 1.067 / 1.041; shuffle 0.898.
- No order effect, target/noise=0.02 (100 replicates): rho_wp (all three) 1.003 (sd 0.003), rejected at 5% in 0% (permutation); headline cells 0.938 (MH rejects 100%); pooled 1.033 / 0.922; shuffle 0.654.
- Bias at tau = 0.90, argmax/noise=0.02: rho_wp, all three -0.042; rho_wp, headline cells -0.033; pooled, all three +0.041; pooled, headline cells +0.040; plain shuffle -0.250; rho_wp / classifier's, all three -0.003.
- Bias at tau = 0.90, sampled/noise=0.02: rho_wp, all three -0.009; rho_wp, headline cells -0.006; pooled, all three +0.056; pooled, headline cells +0.033; plain shuffle -0.077; rho_wp / classifier's, all three +0.032.
- Bias at tau = 0.90, target/noise=0.02: rho_wp, all three -0.007; rho_wp, headline cells -0.068; pooled, all three +0.011; pooled, headline cells -0.083; plain shuffle -0.311; rho_wp / classifier's, all three +0.033.
- argmax/noise=0: the judges' rho_wp 0.897 (all three) corresponds to tau 0.946; headline 0.826 to tau 0.868.
- argmax/noise=0.02: the judges' rho_wp 0.897 (all three) corresponds to tau 0.934; headline 0.826 to tau 0.865.
- argmax/noise=0.135: the judges' rho_wp 0.897 (all three) corresponds to tau outside the grid's range [0.916, 0.992]; headline 0.826 to tau outside the grid's range [0.918, 0.995].
- sampled/noise=0: the judges' rho_wp 0.897 (all three) corresponds to tau 0.908; headline 0.826 to tau 0.837.
- sampled/noise=0.02: the judges' rho_wp 0.897 (all three) corresponds to tau 0.905; headline 0.826 to tau 0.833.
- sampled/noise=0.135: the judges' rho_wp 0.897 (all three) corresponds to tau 0.899; headline 0.826 to tau outside the grid's range [0.872, 0.999].
- target/noise=0: the judges' rho_wp 0.897 (all three) corresponds to tau 0.903; headline 0.826 to tau 0.901.
- target/noise=0.02: the judges' rho_wp 0.897 (all three) corresponds to tau 0.903; headline 0.826 to tau 0.894.
- target/noise=0.135: the judges' rho_wp 0.897 (all three) corresponds to tau 0.903; headline 0.826 to tau 0.868.

## Content models and the real labels

Goal-only classifiers (cross-fitted LinearSVC by file, as the paper's control): full state accuracy 0.744, goal target only 0.517. Soft full-state content draws from softmax(score / T), T = 0.124, set so that at gamma = 0 and no noise far pairs (lag 3-10) switch 0.180 of the time, as the judges' do. The two argmax models are deterministic in the goal. Their real labels (no synthetic order, no noise) are the gamma = 0, noise = 0 cells below.

| labels | rho_wp all3 | rho_wp headline | pooled all3 | pooled headline | shuffle | adjacent switch | far switch |
|---|---|---|---|---|---|---|---|
| judges' consensus (real) | 0.897 | 0.826 | 0.887 | 0.783 | 0.655 | 0.109 | 0.180 |
| full-state classifier | 0.957 | 0.979 | 1.090 | 1.095 | 0.614 | 0.066 | 0.108 |
| target classifier | 1.003 | 0.930 | 1.039 | 0.910 | 0.618 | 0.244 | 0.429 |

## No order effect (gamma = 0)

Rejection = share of replicates with one-sided p < 0.05 (permutation: 200 stratified permutations, all-three cells; MH: Mantel-Haenszel z).

| condition | reps | rho_wp all3 mean (sd) | rho_wp headline | pooled all3 | pooled headline | shuffle | reject perm (all3) | reject MH (all3) | reject MH (headline) |
|---|---|---|---|---|---|---|---|---|---|
| argmax/noise=0 | 1 | 0.957 (0.000) | 0.979 | 1.090 | 1.095 | 0.614 | 1.00 | 1.00 | 1.00 |
| argmax/noise=0.02 | 100 | 0.973 (0.008) | 0.988 | 1.056 | 1.058 | 0.721 | 0.74 | 0.75 | 0.30 |
| argmax/noise=0.135 | 100 | 0.992 (0.007) | 0.995 | 1.014 | 1.014 | 0.908 | 0.13 | 0.19 | 0.13 |
| sampled/noise=0 | 100 | 0.991 (0.008) | 0.995 | 1.084 | 1.052 | 0.877 | 0.16 | 0.18 | 0.15 |
| sampled/noise=0.02 | 100 | 0.994 (0.008) | 0.998 | 1.067 | 1.041 | 0.898 | 0.14 | 0.12 | 0.10 |
| sampled/noise=0.135 | 100 | 0.999 (0.006) | 0.999 | 1.027 | 1.017 | 0.957 | 0.02 | 0.03 | 0.05 |
| target/noise=0 | 1 | 1.003 (0.000) | 0.930 | 1.039 | 0.910 | 0.618 | 0.00 | 0.00 | 1.00 |
| target/noise=0.02 | 100 | 1.003 (0.003) | 0.938 | 1.033 | 0.922 | 0.654 | 0.00 | 0.00 | 1.00 |
| target/noise=0.135 | 100 | 1.002 (0.005) | 0.967 | 1.017 | 0.962 | 0.796 | 0.01 | 0.03 | 1.00 |

## Bias where the true effect is 0.90

Mean estimate minus tau, interpolated over gamma at tau (all-three matched adjacent pairs) = 0.90.

| condition | rho_wp, all three | rho_wp, headline cells | pooled, all three | pooled, headline cells | plain shuffle | rho_wp / classifier's, all three |
|---|---|---|---|---|---|---|
| argmax/noise=0 | -0.049 | -0.037 | +0.067 | +0.066 | -0.350 | -0.010 |
| argmax/noise=0.02 | -0.042 | -0.033 | +0.041 | +0.040 | -0.250 | -0.003 |
| sampled/noise=0 | -0.011 | -0.010 | +0.071 | +0.042 | -0.098 | +0.029 |
| sampled/noise=0.02 | -0.009 | -0.006 | +0.056 | +0.033 | -0.077 | +0.032 |
| sampled/noise=0.135 | -0.002 | -0.003 | +0.023 | +0.014 | -0.019 | +0.038 |
| target/noise=0 | -0.006 | -0.075 | +0.005 | -0.099 | -0.345 | +0.034 |
| target/noise=0.02 | -0.007 | -0.068 | +0.011 | -0.083 | -0.311 | +0.033 |
| target/noise=0.135 | -0.007 | -0.042 | +0.009 | -0.039 | -0.176 | +0.034 |

## Every cell

tau = true ratio of adjacent switches to what goal content alone gives on the same pairs (exact; matched adjacent pairs of the same cells, all adjacent pairs for the shuffle ratio). Means over replicates; bias = mean - tau.

| content | noise | gamma | reps | tau (all3) | rho_wp all3 (sd) | bias | tau (headline) | rho_wp headline | bias | pooled all3 | bias | pooled headline | bias | tau (all adj.) | shuffle | bias | reject (perm) | reject (MH) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| argmax | 0 | 0 | 1 | 1.000 | 0.957 (0.000) | -0.043 | 1.000 | 0.979 | -0.021 | 1.090 | +0.090 | 1.095 | +0.095 | 1.000 | 0.614 | -0.386 | 1.00 | 1.00 |
| argmax | 0 | 0.025 | 1 | 0.978 | 0.932 (0.000) | -0.047 | 0.979 | 0.953 | -0.026 | 1.065 | +0.086 | 1.068 | +0.089 | 0.984 | 0.606 | -0.377 | 1.00 | 1.00 |
| argmax | 0 | 0.05 | 1 | 0.956 | 0.906 (0.000) | -0.050 | 0.957 | 0.926 | -0.031 | 1.033 | +0.077 | 1.039 | +0.081 | 0.967 | 0.596 | -0.371 | 1.00 | 1.00 |
| argmax | 0 | 0.1 | 1 | 0.913 | 0.867 (0.000) | -0.045 | 0.914 | 0.880 | -0.035 | 0.985 | +0.072 | 0.987 | +0.072 | 0.933 | 0.578 | -0.355 | 1.00 | 1.00 |
| argmax | 0 | 0.15 | 1 | 0.869 | 0.812 (0.000) | -0.056 | 0.871 | 0.829 | -0.043 | 0.922 | +0.053 | 0.924 | +0.052 | 0.899 | 0.561 | -0.338 | 1.00 | 1.00 |
| argmax | 0 | 0.2 | 1 | 0.825 | 0.774 (0.000) | -0.051 | 0.828 | 0.786 | -0.042 | 0.875 | +0.050 | 0.872 | +0.044 | 0.863 | 0.542 | -0.321 | 1.00 | 1.00 |
| argmax | 0 | 0.3 | 1 | 0.735 | 0.665 (0.000) | -0.070 | 0.741 | 0.684 | -0.057 | 0.772 | +0.036 | 0.772 | +0.031 | 0.789 | 0.506 | -0.283 | 1.00 | 1.00 |
| argmax | 0 | 0.4 | 1 | 0.645 | 0.570 (0.000) | -0.075 | 0.652 | 0.581 | -0.071 | 0.665 | +0.020 | 0.662 | +0.010 | 0.709 | 0.457 | -0.252 | 1.00 | 1.00 |
| argmax | 0.02 | 0 | 100 | 1.000 | 0.973 (0.008) | -0.027 | 1.000 | 0.988 | -0.012 | 1.056 | +0.056 | 1.058 | +0.058 | 1.000 | 0.721 | -0.279 | 0.74 | 0.75 |
| argmax | 0.02 | 0.025 | 100 | 0.986 | 0.956 (0.008) | -0.030 | 0.986 | 0.972 | -0.014 | 1.039 | +0.053 | 1.042 | +0.056 | 0.990 | 0.715 | -0.275 | 1.00 | 1.00 |
| argmax | 0.02 | 0.05 | 100 | 0.972 | 0.939 (0.008) | -0.032 | 0.972 | 0.954 | -0.018 | 1.023 | +0.051 | 1.025 | +0.053 | 0.980 | 0.708 | -0.271 | 1.00 | 1.00 |
| argmax | 0.02 | 0.1 | 100 | 0.943 | 0.907 (0.009) | -0.036 | 0.944 | 0.920 | -0.024 | 0.990 | +0.047 | 0.992 | +0.047 | 0.959 | 0.696 | -0.263 | 1.00 | 1.00 |
| argmax | 0.02 | 0.15 | 100 | 0.914 | 0.874 (0.010) | -0.041 | 0.917 | 0.886 | -0.030 | 0.958 | +0.043 | 0.959 | +0.042 | 0.938 | 0.683 | -0.255 | 1.00 | 1.00 |
| argmax | 0.02 | 0.2 | 100 | 0.886 | 0.842 (0.010) | -0.044 | 0.888 | 0.853 | -0.036 | 0.925 | +0.040 | 0.927 | +0.038 | 0.916 | 0.670 | -0.246 | 1.00 | 1.00 |
| argmax | 0.02 | 0.3 | 100 | 0.827 | 0.779 (0.010) | -0.049 | 0.832 | 0.788 | -0.044 | 0.862 | +0.035 | 0.862 | +0.030 | 0.870 | 0.644 | -0.226 | 1.00 | 1.00 |
| argmax | 0.02 | 0.4 | 100 | 0.768 | 0.718 (0.012) | -0.050 | 0.774 | 0.726 | -0.048 | 0.801 | +0.032 | 0.800 | +0.026 | 0.821 | 0.617 | -0.204 | 1.00 | 1.00 |
| argmax | 0.135 | 0 | 100 | 1.000 | 0.992 (0.007) | -0.008 | 1.000 | 0.995 | -0.005 | 1.014 | +0.014 | 1.014 | +0.014 | 1.000 | 0.908 | -0.092 | 0.13 | 0.19 |
| argmax | 0.135 | 0.025 | 100 | 0.996 | 0.987 (0.007) | -0.009 | 0.996 | 0.991 | -0.005 | 1.010 | +0.014 | 1.010 | +0.014 | 0.997 | 0.906 | -0.091 | 0.42 | 0.48 |
| argmax | 0.135 | 0.05 | 100 | 0.992 | 0.982 (0.007) | -0.010 | 0.992 | 0.986 | -0.007 | 1.005 | +0.013 | 1.005 | +0.013 | 0.995 | 0.904 | -0.091 | 0.69 | 0.74 |
| argmax | 0.135 | 0.1 | 100 | 0.984 | 0.972 (0.007) | -0.011 | 0.984 | 0.976 | -0.009 | 0.997 | +0.013 | 0.997 | +0.013 | 0.989 | 0.900 | -0.089 | 0.94 | 0.99 |
| argmax | 0.135 | 0.15 | 100 | 0.976 | 0.963 (0.007) | -0.013 | 0.977 | 0.966 | -0.011 | 0.988 | +0.013 | 0.989 | +0.012 | 0.984 | 0.896 | -0.088 | 1.00 | 1.00 |
| argmax | 0.135 | 0.2 | 100 | 0.968 | 0.953 (0.007) | -0.015 | 0.969 | 0.956 | -0.012 | 0.980 | +0.012 | 0.980 | +0.011 | 0.978 | 0.892 | -0.086 | 1.00 | 1.00 |
| argmax | 0.135 | 0.3 | 100 | 0.951 | 0.934 (0.007) | -0.017 | 0.953 | 0.937 | -0.016 | 0.963 | +0.012 | 0.963 | +0.010 | 0.966 | 0.884 | -0.082 | 1.00 | 1.00 |
| argmax | 0.135 | 0.4 | 100 | 0.934 | 0.916 (0.007) | -0.018 | 0.936 | 0.918 | -0.018 | 0.946 | +0.012 | 0.946 | +0.009 | 0.953 | 0.877 | -0.076 | 1.00 | 1.00 |
| sampled | 0 | 0 | 100 | 1.000 | 0.991 (0.008) | -0.009 | 1.000 | 0.995 | -0.005 | 1.084 | +0.084 | 1.052 | +0.052 | 1.000 | 0.877 | -0.123 | 0.16 | 0.18 |
| sampled | 0 | 0.025 | 100 | 0.976 | 0.966 (0.008) | -0.010 | 0.976 | 0.969 | -0.007 | 1.056 | +0.081 | 1.025 | +0.049 | 0.977 | 0.859 | -0.117 | 0.98 | 0.99 |
| sampled | 0 | 0.05 | 100 | 0.951 | 0.941 (0.009) | -0.010 | 0.952 | 0.944 | -0.008 | 1.028 | +0.077 | 0.998 | +0.047 | 0.953 | 0.842 | -0.111 | 1.00 | 1.00 |
| sampled | 0 | 0.1 | 100 | 0.903 | 0.891 (0.009) | -0.011 | 0.903 | 0.893 | -0.010 | 0.974 | +0.071 | 0.945 | +0.042 | 0.906 | 0.808 | -0.099 | 1.00 | 1.00 |
| sampled | 0 | 0.15 | 100 | 0.854 | 0.842 (0.008) | -0.011 | 0.855 | 0.843 | -0.011 | 0.920 | +0.066 | 0.894 | +0.039 | 0.859 | 0.773 | -0.086 | 1.00 | 1.00 |
| sampled | 0 | 0.2 | 100 | 0.805 | 0.794 (0.009) | -0.011 | 0.806 | 0.794 | -0.012 | 0.867 | +0.062 | 0.842 | +0.036 | 0.812 | 0.739 | -0.073 | 1.00 | 1.00 |
| sampled | 0 | 0.3 | 100 | 0.707 | 0.699 (0.008) | -0.008 | 0.709 | 0.699 | -0.010 | 0.764 | +0.056 | 0.742 | +0.033 | 0.717 | 0.670 | -0.048 | 1.00 | 1.00 |
| sampled | 0 | 0.4 | 100 | 0.610 | 0.609 (0.008) | -0.000 | 0.612 | 0.609 | -0.003 | 0.665 | +0.055 | 0.645 | +0.033 | 0.622 | 0.600 | -0.021 | 1.00 | 1.00 |
| sampled | 0.02 | 0 | 100 | 1.000 | 0.994 (0.008) | -0.006 | 1.000 | 0.998 | -0.002 | 1.067 | +0.067 | 1.041 | +0.041 | 1.000 | 0.898 | -0.102 | 0.14 | 0.12 |
| sampled | 0.02 | 0.025 | 100 | 0.980 | 0.973 (0.009) | -0.007 | 0.981 | 0.977 | -0.003 | 1.045 | +0.064 | 1.020 | +0.039 | 0.981 | 0.884 | -0.097 | 0.83 | 0.89 |
| sampled | 0.02 | 0.05 | 100 | 0.961 | 0.953 (0.008) | -0.008 | 0.961 | 0.957 | -0.004 | 1.023 | +0.062 | 0.999 | +0.037 | 0.963 | 0.870 | -0.092 | 1.00 | 1.00 |
| sampled | 0.02 | 0.1 | 100 | 0.922 | 0.913 (0.008) | -0.008 | 0.922 | 0.917 | -0.006 | 0.980 | +0.058 | 0.957 | +0.035 | 0.925 | 0.843 | -0.083 | 1.00 | 1.00 |
| sampled | 0.02 | 0.15 | 100 | 0.883 | 0.874 (0.008) | -0.009 | 0.883 | 0.877 | -0.006 | 0.938 | +0.055 | 0.916 | +0.032 | 0.888 | 0.815 | -0.073 | 1.00 | 1.00 |
| sampled | 0.02 | 0.2 | 100 | 0.844 | 0.834 (0.009) | -0.010 | 0.844 | 0.837 | -0.008 | 0.896 | +0.052 | 0.874 | +0.030 | 0.850 | 0.787 | -0.063 | 1.00 | 1.00 |
| sampled | 0.02 | 0.3 | 100 | 0.766 | 0.758 (0.009) | -0.008 | 0.767 | 0.760 | -0.007 | 0.814 | +0.048 | 0.795 | +0.028 | 0.774 | 0.732 | -0.043 | 1.00 | 1.00 |
| sampled | 0.02 | 0.4 | 100 | 0.687 | 0.686 (0.008) | -0.001 | 0.688 | 0.687 | -0.001 | 0.735 | +0.048 | 0.718 | +0.030 | 0.698 | 0.678 | -0.020 | 1.00 | 1.00 |
| sampled | 0.135 | 0 | 100 | 1.000 | 0.999 (0.006) | -0.001 | 1.000 | 0.999 | -0.001 | 1.027 | +0.027 | 1.017 | +0.017 | 1.000 | 0.957 | -0.043 | 0.02 | 0.03 |
| sampled | 0.135 | 0.025 | 100 | 0.992 | 0.990 (0.006) | -0.002 | 0.992 | 0.991 | -0.001 | 1.018 | +0.026 | 1.009 | +0.017 | 0.992 | 0.951 | -0.042 | 0.23 | 0.39 |
| sampled | 0.135 | 0.05 | 100 | 0.984 | 0.982 (0.006) | -0.002 | 0.984 | 0.982 | -0.002 | 1.010 | +0.026 | 1.000 | +0.016 | 0.985 | 0.945 | -0.040 | 0.78 | 0.95 |
| sampled | 0.135 | 0.1 | 100 | 0.968 | 0.965 (0.006) | -0.003 | 0.968 | 0.966 | -0.003 | 0.993 | +0.025 | 0.983 | +0.015 | 0.970 | 0.933 | -0.037 | 1.00 | 1.00 |
| sampled | 0.135 | 0.15 | 100 | 0.952 | 0.949 (0.006) | -0.003 | 0.952 | 0.949 | -0.003 | 0.976 | +0.024 | 0.967 | +0.015 | 0.955 | 0.921 | -0.033 | 1.00 | 1.00 |
| sampled | 0.135 | 0.2 | 100 | 0.936 | 0.933 (0.006) | -0.003 | 0.936 | 0.933 | -0.003 | 0.960 | +0.024 | 0.951 | +0.014 | 0.939 | 0.910 | -0.029 | 1.00 | 1.00 |
| sampled | 0.135 | 0.3 | 100 | 0.904 | 0.901 (0.006) | -0.003 | 0.904 | 0.901 | -0.003 | 0.927 | +0.023 | 0.918 | +0.014 | 0.909 | 0.888 | -0.021 | 1.00 | 1.00 |
| sampled | 0.135 | 0.4 | 100 | 0.872 | 0.872 (0.006) | +0.000 | 0.872 | 0.872 | -0.000 | 0.896 | +0.025 | 0.888 | +0.016 | 0.878 | 0.867 | -0.010 | 1.00 | 1.00 |
| target | 0 | 0 | 1 | 1.000 | 1.003 (0.000) | +0.003 | 1.000 | 0.930 | -0.070 | 1.039 | +0.039 | 0.910 | -0.090 | 1.000 | 0.618 | -0.382 | 0.00 | 0.00 |
| target | 0 | 0.025 | 1 | 0.977 | 0.980 (0.000) | +0.003 | 0.978 | 0.909 | -0.069 | 1.010 | +0.033 | 0.887 | -0.091 | 0.983 | 0.609 | -0.374 | 1.00 | 1.00 |
| target | 0 | 0.05 | 1 | 0.954 | 0.954 (0.000) | +0.000 | 0.956 | 0.884 | -0.072 | 0.975 | +0.021 | 0.861 | -0.095 | 0.965 | 0.600 | -0.365 | 1.00 | 1.00 |
| target | 0 | 0.1 | 1 | 0.908 | 0.902 (0.000) | -0.006 | 0.911 | 0.837 | -0.074 | 0.913 | +0.006 | 0.813 | -0.099 | 0.929 | 0.581 | -0.348 | 1.00 | 1.00 |
| target | 0 | 0.15 | 1 | 0.861 | 0.852 (0.000) | -0.010 | 0.867 | 0.790 | -0.077 | 0.860 | -0.002 | 0.768 | -0.099 | 0.892 | 0.563 | -0.330 | 1.00 | 1.00 |
| target | 0 | 0.2 | 1 | 0.815 | 0.807 (0.000) | -0.008 | 0.822 | 0.748 | -0.074 | 0.808 | -0.006 | 0.727 | -0.095 | 0.854 | 0.545 | -0.309 | 1.00 | 1.00 |
| target | 0 | 0.3 | 1 | 0.721 | 0.708 (0.000) | -0.013 | 0.731 | 0.655 | -0.075 | 0.704 | -0.016 | 0.639 | -0.092 | 0.775 | 0.506 | -0.269 | 1.00 | 1.00 |
| target | 0 | 0.4 | 1 | 0.626 | 0.610 (0.000) | -0.016 | 0.638 | 0.566 | -0.072 | 0.608 | -0.018 | 0.557 | -0.081 | 0.691 | 0.464 | -0.227 | 1.00 | 1.00 |
| target | 0.02 | 0 | 100 | 1.000 | 1.003 (0.003) | +0.003 | 1.000 | 0.938 | -0.062 | 1.033 | +0.033 | 0.922 | -0.078 | 1.000 | 0.654 | -0.346 | 0.00 | 0.00 |
| target | 0.02 | 0.025 | 100 | 0.980 | 0.980 (0.003) | +0.001 | 0.981 | 0.917 | -0.064 | 1.007 | +0.028 | 0.901 | -0.080 | 0.985 | 0.646 | -0.339 | 1.00 | 1.00 |
| target | 0.02 | 0.05 | 100 | 0.959 | 0.958 (0.004) | -0.001 | 0.961 | 0.896 | -0.065 | 0.982 | +0.022 | 0.880 | -0.081 | 0.970 | 0.638 | -0.332 | 1.00 | 1.00 |
| target | 0.02 | 0.1 | 100 | 0.918 | 0.913 (0.004) | -0.005 | 0.922 | 0.855 | -0.067 | 0.932 | +0.014 | 0.840 | -0.082 | 0.939 | 0.622 | -0.318 | 1.00 | 1.00 |
| target | 0.02 | 0.15 | 100 | 0.877 | 0.868 (0.005) | -0.009 | 0.883 | 0.814 | -0.069 | 0.884 | +0.007 | 0.800 | -0.083 | 0.908 | 0.605 | -0.303 | 1.00 | 1.00 |
| target | 0.02 | 0.2 | 100 | 0.836 | 0.824 (0.005) | -0.012 | 0.843 | 0.774 | -0.070 | 0.837 | +0.001 | 0.761 | -0.082 | 0.876 | 0.588 | -0.288 | 1.00 | 1.00 |
| target | 0.02 | 0.3 | 100 | 0.753 | 0.739 (0.006) | -0.014 | 0.764 | 0.696 | -0.068 | 0.748 | -0.005 | 0.686 | -0.077 | 0.808 | 0.553 | -0.254 | 1.00 | 1.00 |
| target | 0.02 | 0.4 | 100 | 0.669 | 0.657 (0.005) | -0.012 | 0.682 | 0.621 | -0.062 | 0.665 | -0.004 | 0.615 | -0.067 | 0.736 | 0.518 | -0.218 | 1.00 | 1.00 |
| target | 0.135 | 0 | 100 | 1.000 | 1.002 (0.005) | +0.002 | 1.000 | 0.967 | -0.033 | 1.017 | +0.017 | 0.962 | -0.038 | 1.000 | 0.796 | -0.204 | 0.01 | 0.03 |
| target | 0.135 | 0.025 | 100 | 0.989 | 0.990 (0.005) | +0.001 | 0.990 | 0.955 | -0.035 | 1.005 | +0.016 | 0.951 | -0.038 | 0.993 | 0.791 | -0.201 | 0.51 | 0.75 |
| target | 0.135 | 0.05 | 100 | 0.978 | 0.978 (0.005) | -0.000 | 0.979 | 0.944 | -0.036 | 0.993 | +0.015 | 0.941 | -0.039 | 0.985 | 0.787 | -0.199 | 0.99 | 1.00 |
| target | 0.135 | 0.1 | 100 | 0.956 | 0.953 (0.005) | -0.003 | 0.959 | 0.921 | -0.038 | 0.968 | +0.013 | 0.919 | -0.040 | 0.971 | 0.778 | -0.193 | 1.00 | 1.00 |
| target | 0.135 | 0.15 | 100 | 0.934 | 0.929 (0.005) | -0.005 | 0.938 | 0.898 | -0.040 | 0.944 | +0.011 | 0.898 | -0.040 | 0.955 | 0.769 | -0.187 | 1.00 | 1.00 |
| target | 0.135 | 0.2 | 100 | 0.911 | 0.905 (0.005) | -0.006 | 0.917 | 0.876 | -0.041 | 0.921 | +0.010 | 0.877 | -0.040 | 0.940 | 0.760 | -0.180 | 1.00 | 1.00 |
| target | 0.135 | 0.3 | 100 | 0.866 | 0.857 (0.005) | -0.009 | 0.875 | 0.832 | -0.043 | 0.874 | +0.008 | 0.836 | -0.038 | 0.907 | 0.742 | -0.165 | 1.00 | 1.00 |
| target | 0.135 | 0.4 | 100 | 0.821 | 0.813 (0.006) | -0.008 | 0.832 | 0.791 | -0.041 | 0.830 | +0.009 | 0.797 | -0.035 | 0.872 | 0.724 | -0.147 | 1.00 | 1.00 |

## What the judges' observed ratios correspond to

True effect tau at which the simulated mean estimator equals the judges' observed value (linear interpolation over gamma).

| condition | estimator | observed | tau | gamma |
|---|---|---|---|---|
| argmax/noise=0 | rho_wp, all three | 0.897 | 0.946 | 0.062 |
| argmax/noise=0 | rho_wp, headline cells | 0.826 | 0.868 | 0.154 |
| argmax/noise=0 | pooled, all three | 0.887 | 0.836 | 0.187 |
| argmax/noise=0 | pooled, headline cells | 0.783 | 0.750 | 0.290 |
| argmax/noise=0 | plain shuffle | 0.655 | outside the grid's range [0.457, 0.614] |  |
| argmax/noise=0.02 | rho_wp, all three | 0.897 | 0.934 | 0.115 |
| argmax/noise=0.02 | rho_wp, headline cells | 0.826 | 0.865 | 0.242 |
| argmax/noise=0.02 | pooled, all three | 0.887 | 0.850 | 0.261 |
| argmax/noise=0.02 | pooled, headline cells | 0.783 | outside the grid's range [0.800, 1.058] |  |
| argmax/noise=0.02 | plain shuffle | 0.655 | 0.889 | 0.258 |
| argmax/noise=0.135 | rho_wp, all three | 0.897 | outside the grid's range [0.916, 0.992] |  |
| argmax/noise=0.135 | rho_wp, headline cells | 0.826 | outside the grid's range [0.918, 0.995] |  |
| argmax/noise=0.135 | pooled, all three | 0.887 | outside the grid's range [0.946, 1.014] |  |
| argmax/noise=0.135 | pooled, headline cells | 0.783 | outside the grid's range [0.946, 1.014] |  |
| argmax/noise=0.135 | plain shuffle | 0.655 | outside the grid's range [0.877, 0.908] |  |
| sampled/noise=0 | rho_wp, all three | 0.897 | 0.908 | 0.095 |
| sampled/noise=0 | rho_wp, headline cells | 0.826 | 0.837 | 0.168 |
| sampled/noise=0 | pooled, all three | 0.887 | 0.823 | 0.182 |
| sampled/noise=0 | pooled, headline cells | 0.783 | 0.749 | 0.259 |
| sampled/noise=0 | plain shuffle | 0.655 | 0.697 | 0.322 |
| sampled/noise=0.02 | rho_wp, all three | 0.897 | 0.905 | 0.121 |
| sampled/noise=0.02 | rho_wp, headline cells | 0.826 | 0.833 | 0.214 |
| sampled/noise=0.02 | pooled, all three | 0.887 | 0.835 | 0.211 |
| sampled/noise=0.02 | pooled, headline cells | 0.783 | 0.754 | 0.316 |
| sampled/noise=0.02 | plain shuffle | 0.655 | outside the grid's range [0.678, 0.898] |  |
| sampled/noise=0.135 | rho_wp, all three | 0.897 | 0.899 | 0.316 |
| sampled/noise=0.135 | rho_wp, headline cells | 0.826 | outside the grid's range [0.872, 0.999] |  |
| sampled/noise=0.135 | pooled, all three | 0.887 | outside the grid's range [0.896, 1.027] |  |
| sampled/noise=0.135 | pooled, headline cells | 0.783 | outside the grid's range [0.888, 1.017] |  |
| sampled/noise=0.135 | plain shuffle | 0.655 | outside the grid's range [0.867, 0.957] |  |
| target/noise=0 | rho_wp, all three | 0.897 | 0.903 | 0.105 |
| target/noise=0 | rho_wp, headline cells | 0.826 | 0.901 | 0.112 |
| target/noise=0 | pooled, all three | 0.887 | 0.884 | 0.125 |
| target/noise=0 | pooled, headline cells | 0.783 | 0.881 | 0.133 |
| target/noise=0 | plain shuffle | 0.655 | outside the grid's range [0.464, 0.618] |  |
| target/noise=0.02 | rho_wp, all three | 0.897 | 0.903 | 0.118 |
| target/noise=0.02 | rho_wp, headline cells | 0.826 | 0.894 | 0.136 |
| target/noise=0.02 | pooled, all three | 0.887 | 0.880 | 0.147 |
| target/noise=0.02 | pooled, headline cells | 0.783 | 0.865 | 0.172 |
| target/noise=0.02 | plain shuffle | 0.655 | outside the grid's range [0.518, 0.654] |  |
| target/noise=0.135 | rho_wp, all three | 0.897 | 0.903 | 0.218 |
| target/noise=0.135 | rho_wp, headline cells | 0.826 | 0.868 | 0.315 |
| target/noise=0.135 | pooled, all three | 0.887 | 0.878 | 0.274 |
| target/noise=0.135 | pooled, headline cells | 0.783 | outside the grid's range [0.797, 0.962] |  |
| target/noise=0.135 | plain shuffle | 0.655 | outside the grid's range [0.724, 0.796] |  |

## Caveats

- Labels are synthetic; proofs, goal states, labelled positions, pairs and similarity cells are real, so matching coverage and the residual content differences inside a cell are those of the paper's analysis.
- The content models are goal-only classifiers trained on the judges' labels; a residue that only features neither classifier uses could create is not tested. The full-state and target models bracket the judges on the Jaccard-bin switch profile but neither reproduces the judges' strong lag gradient (real shuffle ratio 0.65).
- The order effect is a first-order copy of the previous latent label; stickiness that reaches lag 3+ would also lower the far pairs' switch rate, so rho_wp under-states it (here the copy chain reaches lag 3 with weight gamma^3).
- Independent flip noise at the kappa-matched rate (0.135, the rate that alone would give the judges' raw agreement of 0.73) is a stress test: it gives switch rates far above the judges' (far pairs in the most similar Jaccard bin switch 5-7%), so most of the judges' disagreement must be consistent across near-identical goals, i.e. part of 'content' here. 0.02 is about the largest independent noise those pairs allow, and is the figure's level.
