function tests = test_batch
tests = functiontests(localfunctions);
end

function testMultipleROIHeadlessBatch(testCase)
project = io.createDemoProject();
folder = tempname;
mkdir(folder);
cleanup = onCleanup(@()rmdir(folder,'s'));
projectPath = fullfile(folder,'demo.mat');
io.saveProject(project,projectPath);
roiA = model.ROISpec('name',"Center",'centerMM',[0,0]);
roiB = model.ROISpec('name',"Offset",'centerMM',[20,0]);
result = htrbench.runBatch(projectPath,[roiA,roiB], ...
    fullfile(folder,'reports'));
verifyEqual(testCase,height(result.summary),4);
verifyEqual(testCase,result.summary.ROI, ...
    ["Center";"Center";"Offset";"Offset"]);
verifyTrue(testCase,isfile(result.summaryCSV));
verifyTrue(testCase,isfile( ...
    fullfile(folder,'reports','roi_001','HTR_comparison.csv')));
verifyTrue(testCase,isfile( ...
    fullfile(folder,'reports','roi_002','P_ROI_vs_T.png')));
html = fileread(fullfile(folder,'reports','roi_001','HTR_report.html'));
verifyTrue(testCase,contains(html,'<svg'));
verifyTrue(testCase,contains(html,'P_diffused'));
verifyTrue(testCase,contains(html,'Q_Cu'));
verifyFalse(testCase,contains(html,'<script src='));
end
