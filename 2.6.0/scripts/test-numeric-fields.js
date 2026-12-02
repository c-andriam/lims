'use strict';
const assert = require('assert');
const normalize = require('../addons/senaite.trimeta.samplefields/senaite/trimeta/samplefields/browser/resources/numeric_fields.js');
[['12,5','12.5'], ['-12,5','-12.5'], ['+12,5','+12.5'],
 ['1,25e-3','1.25e-3'], ['0,00','0.00'], ['12.5','12.5'],
 ['1,234.5','1,234.5'], ['1,2,3','1,2,3']].forEach(([input, expected]) => {
  assert.strictEqual(normalize(input), expected);
});
console.log('8 controles de conversion decimale passes');

const display = normalize.displayDecimal;
[['450.50',true,'450,50'], ['4',true,'4,00'], ['0.001',true,'0,001'],
 ['12.',false,'12,'], ['12.5',false,'12,5'], ['-0.5',true,'-0,50'],
 ['',true,''], ['1,2.3',true,'1,2.3'], ['12,50',true,'12,50']].forEach(([input,pad,expected]) => {
  assert.strictEqual(display(input,pad), expected);
});
console.log('9 controles de presentation FR passes');
