function result = runBatch(projectFile,roiPresets,outDir,mode)
%RUNBATCH Recalculate one or more physical ROIs without opening a UI.
project = io.loadProject(projectFile);
if nargin < 2 || isempty(roiPresets), roiPresets = project.roi; end
if nargin < 3 || isempty(outDir)
    error('HTRBench:InvalidPath','Provide an output folder for batch results.');
end
if nargin < 4 || isempty(mode), mode = project.normalizationMode; end
if ~isa(roiPresets,'model.ROISpec')
    error('HTRBench:InvalidROI','Batch ROIs must be model.ROISpec values.');
end
if isempty(roiPresets)
    error('HTRBench:InvalidROI','At least one ROI is required.');
end
outDir = char(string(outDir));
if ~isfolder(outDir), mkdir(outDir); end
count = numel(roiPresets);
paths = cell(count,1);
summaries = cell(count,1);
for k = 1:count
    roiPresets(k).validate();
    project.roi = roiPresets(k);
    comparison = physics.compareHTRs(project,20,mode);
    if count == 1
        folder = outDir;
    else
        folder = fullfile(outDir,sprintf('roi_%03d',k));
    end
    paths{k} = io.exportComparisonReport(project,comparison,folder);
    summary = comparison.summary;
    summary.ROI = repmat(string(roiPresets(k).name),height(summary),1);
    summary = movevars(summary,'ROI','Before',1);
    summaries{k} = summary;
end
combined = vertcat(summaries{:});
summaryPath = fullfile(outDir,'HTR_batch_summary.csv');
writetable(combined,summaryPath);
result = struct('summary',combined,'summaryCSV',summaryPath, ...
    'reportPaths',{paths});
end
