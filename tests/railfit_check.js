// node tests/railfit_check.js -> JSON of js/railfit.js fits for fake strips
const fs = require('fs'), path = require('path')
const src = fs.readFileSync(path.join(__dirname, '..', 'js', 'railfit.js'), 'utf8').replace('.pragma library', '')
const R = new Function(src + ';return { fit }')()
const tab = (full, sel) => ({ sep: false, full, compact: sel ? full : 40 })
const sep = { sep: true, full: 17, compact: 17 }
const few = [tab(80), sep, tab(100, true)]
const many = [tab(80), sep]; for (let i = 0; i < 9; i++) many.push(tab(110, i === 3))
const huge = [tab(80), sep]; for (let i = 0; i < 30; i++) huge.push(tab(110, i === 3))
console.log(JSON.stringify({ few: R.fit(few, 4, 1000), many: R.fit(many, 4, 700), huge: R.fit(huge, 4, 700) }))
